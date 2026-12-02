"""Unit and integration tests for Tavily client, search, extraction, persistence, and orchestration."""

from collections.abc import Generator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from tavily import MissingAPIKeyError, UsageLimitExceededError

from app.core.config import Settings
from app.db.base import Base
from app.db.models import ResearchSession, ResearchSource
from app.main import create_app
from app.services.llm import GeminiClient, LLMService
from app.services.research import (
    ContentExtractionService,
    GeneratedSearchQueries,
    InvalidURLError,
    ResearchSearchOrchestrator,
    SourceManagementService,
    TavilyAuthenticationError,
    TavilyClientWrapper,
    TavilyRateLimitError,
    TavilyTimeoutError,
    WebSearchService,
    generate_search_queries,
)
from app.services.research.schemas import validate_http_url


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


pytestmark = pytest.mark.anyio


@pytest.fixture
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_path = tmp_path / "test_research.db"
    test_engine: Engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _enable_fks(dbapi_conn: object, _: object) -> None:
        cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


def _make_fake_tavily_sdk(
    *,
    search_mock: AsyncMock | None = None,
    extract_mock: AsyncMock | None = None,
) -> MagicMock:
    sdk = MagicMock()
    sdk.search = search_mock or AsyncMock(return_value={"results": []})
    sdk.extract = extract_mock or AsyncMock(return_value={"results": [], "failed_results": []})
    return sdk


def test_tavily_client_missing_key_and_url_validation() -> None:
    cfg = Settings(app_env="test", tavily_api_key=SecretStr(""))
    wrapper = TavilyClientWrapper(cfg)
    assert wrapper.is_configured is False
    with pytest.raises(TavilyAuthenticationError):
        wrapper.get_client()

    assert validate_http_url("https://arxiv.org/abs/2401.04088") == "https://arxiv.org/abs/2401.04088"
    for bad_url in ("", "javascript:alert(1)", "ftp://example.com/file", "not-a-url"):
        with pytest.raises(InvalidURLError):
            validate_http_url(bad_url)


async def test_web_search_normalizes_deduplicates_and_filters_invalid_urls() -> None:
    search_mock = AsyncMock(
        return_value={
            "results": [
                {
                    "title": "Generative AI Trends 2026",
                    "url": "https://arxiv.org/abs/2501.00001?utm_source=feed",
                    "content": "Overview of multimodal transformers.",
                    "raw_content": "Full paper abstract and benchmarks.",
                    "score": 0.94,
                    "published_date": "2026-02-15",
                },
                {
                    "title": "Duplicate Tracking URL",
                    "url": "https://www.arxiv.org/abs/2501.00001/",
                    "content": "Duplicate snippet",
                    "score": 0.80,
                },
                {
                    "title": "Bad Scheme",
                    "url": "javascript:void(0)",
                    "content": "Should be skipped",
                },
            ]
        }
    )
    cfg = Settings(app_env="test", tavily_search_depth="advanced")
    wrapper = TavilyClientWrapper(cfg, sdk_client=_make_fake_tavily_sdk(search_mock=search_mock))
    service = WebSearchService(wrapper, cfg)

    resp = await service.search_web("Generative AI developments", max_results=5)
    assert resp.total_results == 1
    assert resp.results[0].url == "https://arxiv.org/abs/2501.00001?utm_source=feed"
    assert resp.results[0].domain == "arxiv.org"
    assert resp.results[0].source_type == "academic"
    assert resp.results[0].published_date is not None


async def test_web_search_empty_results() -> None:
    search_mock = AsyncMock(return_value={"results": []})
    cfg = Settings(app_env="test")
    service = WebSearchService(
        TavilyClientWrapper(cfg, sdk_client=_make_fake_tavily_sdk(search_mock=search_mock)),
        cfg,
    )
    resp = await service.search_web("obscure nonexistent topic xyz")
    assert resp.total_results == 0
    assert resp.results == []


async def test_extraction_success_failure_and_size_limit() -> None:
    extract_mock = AsyncMock(
        side_effect=[
            {
                "results": [
                    {
                        "url": "https://example.com/article",
                        "title": "Example Article",
                        "raw_content": "A" * 1200,
                    }
                ],
                "failed_results": [],
            },
            {
                "results": [],
                "failed_results": [
                    {"url": "https://blocked.example.com/paywall", "error": "403 Forbidden"}
                ],
            },
        ]
    )
    cfg = Settings(app_env="test", max_extracted_content_chars=500)
    wrapper = TavilyClientWrapper(cfg, sdk_client=_make_fake_tavily_sdk(extract_mock=extract_mock))
    extractor = ContentExtractionService(wrapper, cfg)

    ok_res = await extractor.extract_url("https://example.com/article")
    assert ok_res.is_accessible is True
    assert ok_res.content_source == "extracted"
    assert ok_res.truncated is True
    assert ok_res.extracted_content is not None and ok_res.extracted_content.endswith("[truncated]")

    fail_res = await extractor.extract_url(
        "https://blocked.example.com/paywall",
        fallback_snippet="Short search snippet.",
    )
    assert fail_res.is_accessible is False
    assert fail_res.content_source == "snippet"
    assert fail_res.extracted_content == "Short search snippet."
    assert fail_res.error_reason == "403 Forbidden"


async def test_tavily_rate_limit_timeout_and_auth_error_handling() -> None:
    rate_limit_mock = AsyncMock(side_effect=UsageLimitExceededError("Quota exceeded"))
    cfg = Settings(app_env="test")
    wrapper_rl = TavilyClientWrapper(
        cfg,
        sdk_client=_make_fake_tavily_sdk(search_mock=rate_limit_mock),
        max_retries=2,
        base_delay=0.005,
    )
    with pytest.raises(TavilyRateLimitError):
        await wrapper_rl.search("AI safety")
    assert rate_limit_mock.await_count == 2

    timeout_mock = AsyncMock(side_effect=TimeoutError("Timed out"))
    wrapper_to = TavilyClientWrapper(
        cfg,
        sdk_client=_make_fake_tavily_sdk(search_mock=timeout_mock),
        max_retries=2,
        base_delay=0.005,
    )
    with pytest.raises(TavilyTimeoutError):
        await wrapper_to.search("AI safety")
    assert timeout_mock.await_count == 2

    auth_mock = AsyncMock(side_effect=MissingAPIKeyError())
    wrapper_auth = TavilyClientWrapper(
        cfg,
        sdk_client=_make_fake_tavily_sdk(search_mock=auth_mock),
        max_retries=3,
        base_delay=0.005,
    )
    with pytest.raises(TavilyAuthenticationError):
        await wrapper_auth.search("AI safety")
    assert auth_mock.await_count == 1


async def test_query_generation_orchestration_and_db_persistence(db_session: Session) -> None:
    session_obj = ResearchSession(
        title="Generative AI Developments",
        research_query="Research the latest developments in Generative AI.",
    )
    db_session.add(session_obj)
    db_session.commit()
    db_session.refresh(session_obj)

    query_schema = GeneratedSearchQueries(
        research_objective="Research the latest developments in Generative AI.",
        recent_developments=["generative AI breakthroughs 2026"],
        research_papers=["diffusion transformer scaling laws arxiv"],
        industry_applications=["enterprise generative AI adoption"],
        technical_limitations=["generative AI hallucination latency limits"],
        future_directions=["reasoning models test time compute future"],
    )
    fake_gemini_sdk = MagicMock()
    fake_gemini_sdk.aio.models.generate_content = AsyncMock(
        return_value=SimpleNamespace(
            text=query_schema.model_dump_json(),
            parsed=query_schema,
            candidates=[],
            usage_metadata=SimpleNamespace(
                prompt_token_count=30, candidates_token_count=50, total_token_count=80
            ),
        )
    )
    fake_gemini_sdk.aio.aclose = AsyncMock()
    fake_gemini_sdk.close = MagicMock()

    cfg = Settings(app_env="test")
    llm_service = LLMService(GeminiClient(cfg, sdk_client=fake_gemini_sdk))

    generated = await generate_search_queries(
        "Research the latest developments in Generative AI.",
        llm_service,
        max_queries=5,
    )
    assert len(generated.deduplicated_queries(max_queries=5)) == 5

    # Mock Tavily returning overlapping URLs across queries to test deduplication + persistence
    search_mock = AsyncMock(
        side_effect=[
            {
                "results": [
                    {
                        "title": "Primary GenAI Paper",
                        "url": "https://arxiv.org/abs/2601.10001",
                        "content": "Abstract snippet.",
                        "raw_content": "Full primary paper content.",
                        "score": 0.96,
                    },
                    {
                        "title": "Industry Report",
                        "url": "https://techblog.example.com/genai-2026",
                        "content": "Industry snippet only.",
                        "raw_content": None,
                        "score": 0.85,
                    },
                ]
            },
            {
                "results": [
                    {
                        # Same URL with tracking query param -> deduplicated
                        "title": "Primary GenAI Paper",
                        "url": "https://arxiv.org/abs/2601.10001?utm_source=search",
                        "content": "Abstract snippet.",
                        "score": 0.91,
                    }
                ]
            },
            {"results": []},
            {"results": []},
            {"results": []},
        ]
    )
    extract_mock = AsyncMock(
        return_value={
            "results": [
                {
                    "url": "https://techblog.example.com/genai-2026",
                    "title": "Industry Report",
                    "raw_content": "Extracted full article body.",
                }
            ],
            "failed_results": [],
        }
    )

    tavily_wrapper = TavilyClientWrapper(
        cfg, sdk_client=_make_fake_tavily_sdk(search_mock=search_mock, extract_mock=extract_mock)
    )
    orchestrator = ResearchSearchOrchestrator(
        llm_service=llm_service,
        search_service=WebSearchService(tavily_wrapper, cfg),
        extraction_service=ContentExtractionService(tavily_wrapper, cfg),
        source_service=SourceManagementService(),
    )

    collection = await orchestrator.execute(
        db_session,
        session_id=session_obj.id,
        research_objective=session_obj.research_query,
        max_queries=5,
        max_results_per_query=3,
    )

    assert len(collection.generated_queries) == 5
    assert len(collection.search_results) == 2
    assert collection.duplicates_removed == 1
    assert len(collection.saved_source_ids) == 2
    # Only the URL missing raw_content was sent to extract()
    extract_mock.assert_awaited_once()

    stored = db_session.execute(
        select(ResearchSource).where(ResearchSource.session_id == session_obj.id)
    ).scalars().all()
    assert len(stored) == 2
    assert all(src.credibility_status == "unassessed" for src in stored)


def test_dev_research_endpoints_in_development_and_blocked_in_production() -> None:
    search_mock = AsyncMock(
        return_value={
            "results": [
                {
                    "title": "GenAI Overview",
                    "url": "https://example.org/genai",
                    "content": "Summary snippet",
                    "score": 0.9,
                }
            ]
        }
    )
    extract_mock = AsyncMock(
        return_value={
            "results": [
                {
                    "url": "https://example.com",
                    "title": "Example Domain",
                    "raw_content": "Example body text.",
                }
            ],
            "failed_results": [],
        }
    )

    dev_cfg = Settings(app_env="development")
    wrapper = TavilyClientWrapper(
        dev_cfg,
        sdk_client=_make_fake_tavily_sdk(search_mock=search_mock, extract_mock=extract_mock),
    )
    dev_app = create_app(
        dev_cfg,
        search_service_override=WebSearchService(wrapper, dev_cfg),
        extraction_service_override=ContentExtractionService(wrapper, dev_cfg),
    )

    with TestClient(dev_app) as client:
        s_res = client.post(
            "/api/v1/research/search",
            json={"query": "Latest developments in Generative AI", "max_results": 5},
        )
        assert s_res.status_code == 200
        assert s_res.json()["total_results"] == 1

        e_res = client.post(
            "/api/v1/research/extract",
            json={"url": "https://example.com"},
        )
        assert e_res.status_code == 200
        assert e_res.json()["is_accessible"] is True
        assert e_res.json()["content_source"] == "extracted"

        bad_url_res = client.post(
            "/api/v1/research/extract",
            json={"url": "javascript:alert(1)"},
        )
        assert bad_url_res.status_code == 400
        assert bad_url_res.json()["error"]["code"] == "invalid_url"

    prod_app = create_app(Settings(app_env="production"))
    with TestClient(prod_app) as prod_client:
        assert (
            prod_client.post("/api/v1/research/search", json={"query": "test"}).status_code == 404
        )
        assert (
            prod_client.post(
                "/api/v1/research/extract", json={"url": "https://example.com"}
            ).status_code
            == 404
        )
