"""Comprehensive tests for the Source Verification and Citation Engine."""

from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.models import ResearchFinding, ResearchSession, ResearchSource, VerifiedClaim
from app.main import create_app
from app.services.llm import GeminiClient, LLMService
from app.services.verification import (
    CitationMappingError,
    CitationService,
    ClaimExtractionService,
    EvidenceMatchingService,
    SourceEvaluationService,
    VerificationService,
    format_citation_string,
)
from app.services.verification.schemas import (
    ClaimExtractionLLMOutput,
    ClaimSchema,
    EvidenceMatchLLMItem,
    EvidenceMatchLLMOutput,
    EvidencePassage,
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


pytestmark = pytest.mark.anyio


@pytest.fixture
def session_factory_fixture(tmp_path: Path) -> Generator[sessionmaker[Session], None, None]:
    db_path = tmp_path / "test_verification.db"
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
    factory = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    try:
        yield factory
    finally:
        test_engine.dispose()


def _make_llm_mock(responder) -> LLMService:
    sdk_client = MagicMock()
    sdk_client.aio.models.generate_content = AsyncMock(side_effect=responder)
    sdk_client.aio.aclose = AsyncMock()
    sdk_client.close = MagicMock()
    return LLMService(GeminiClient(Settings(app_env="test"), sdk_client=sdk_client))


async def test_claim_extraction_and_compound_claim_separation() -> None:
    async def responder(*, contents: str = "", config: object = None, **kwargs: object):
        parsed = ClaimExtractionLLMOutput(
            claims=[
                ClaimSchema(
                    claim_id="c1",
                    claim_text="Sparse MoE reduces active compute FLOPs per token.",
                    finding_id="f1",
                    source_ids=["s1", "fabricated-src"],
                    is_compound_split=True,
                ),
                ClaimSchema(
                    claim_id="c2",
                    claim_text="Sparse MoE increases total model memory footprint.",
                    finding_id="f1",
                    source_ids=["s1"],
                    is_compound_split=True,
                ),
            ]
        )
        return SimpleNamespace(
            text=parsed.model_dump_json(),
            parsed=parsed,
            candidates=[],
            usage_metadata=SimpleNamespace(
                prompt_token_count=20, candidates_token_count=30, total_token_count=50
            ),
        )

    extractor = ClaimExtractionService(_make_llm_mock(responder))
    claims, tokens = await extractor.extract_claims(
        research_query="Evaluate MoE trade-offs",
        findings=[
            {
                "id": "f1",
                "topic": "MoE",
                "finding_text": "Sparse MoE reduces active compute FLOPs per token and increases total memory footprint.",
                "supporting_source_ids": ["s1"],
            }
        ],
        valid_source_ids={"s1"},
    )
    assert len(claims) == 2
    assert all(c.is_compound_split for c in claims)
    assert claims[0].source_ids == ["s1"]  # fabricated-src stripped
    assert tokens == 50


def test_source_evaluation_and_syndicated_duplicate_detection() -> None:
    evaluator = SourceEvaluationService()
    shared_text = (
        "Benchmark evaluation shows sparse routing lowered inference latency by 38% across "
        "batch size 16 workloads while maintaining MMLU accuracy at 84.2% on A100 GPUs. "
        "Memory bandwidth remained the primary bottleneck during decoding."
    )
    sources = [
        {
            "id": "s1",
            "title": "ArXiv Primary Paper",
            "url": "https://arxiv.org/abs/2601.0001",
            "domain": "arxiv.org",
            "source_type": "academic",
            "extracted_content": shared_text,
            "published_date": datetime(2026, 2, 1, tzinfo=UTC),
            "is_accessible": True,
        },
        {
            "id": "s2",
            "title": "Syndicated Reprint Blog",
            "url": "https://reprint-news.example.com/moe-latency",
            "domain": "reprint-news.example.com",
            "source_type": "web",
            "extracted_content": shared_text,  # Syndicated duplicate!
            "published_date": None,
            "is_accessible": True,
        },
        {
            "id": "s3",
            "title": "Paywalled Report",
            "url": "https://paywall.example.com/report",
            "domain": "paywall.example.com",
            "source_type": "web",
            "extracted_content": "",
            "snippet": "",
            "is_accessible": False,
        },
    ]

    evals = evaluator.evaluate_sources(
        sources=sources,
        research_query="sparse routing inference latency benchmarks",
    )
    assert evals[0].indicators.primary_vs_secondary == "primary"
    assert evals[0].indicators.has_publication_date is True
    assert evals[1].indicators.is_duplicate_or_syndicated is True
    assert evals[1].indicators.duplicate_of_source_id == "s1"
    assert evals[1].credibility_status == "syndicated_copy"
    assert evals[2].credibility_status == "inaccessible"


async def test_verification_statuses_corroboration_coverage_and_history(
    session_factory_fixture: sessionmaker[Session],
) -> None:
    s1_id = str(uuid4())
    s2_id = str(uuid4())
    s3_id = str(uuid4())
    s4_id = str(uuid4())

    with session_factory_fixture() as db:
        session_obj = ResearchSession(
            title="Verification Test",
            research_query="Verify LLM scaling and memory claims",
        )
        db.add(session_obj)
        db.flush()
        session_uuid = session_obj.id

        src1 = ResearchSource(
            id=UUID(s1_id),
            session_id=session_uuid,
            title="Primary Benchmark Paper",
            url="https://arxiv.org/abs/2601.1000",
            domain="arxiv.org",
            source_type="academic",
            publisher="arXiv",
            published_date=datetime(2026, 3, 10, tzinfo=UTC),
            extracted_content="Benchmark evaluation measured 38% lower inference latency across 12 tasks with 84% accuracy.",
            is_accessible=True,
        )
        src2 = ResearchSource(
            id=UUID(s2_id),
            session_id=session_uuid,
            title="Syndicated Copy of Primary Paper",
            url="https://mirror.example.org/reprint",
            domain="mirror.example.org",
            source_type="web",
            extracted_content="Benchmark evaluation measured 38% lower inference latency across 12 tasks with 84% accuracy.",
            is_accessible=True,
        )
        src3 = ResearchSource(
            id=UUID(s3_id),
            session_id=session_uuid,
            title="Independent Systems Study",
            url="https://systems-lab.edu/eval",
            domain="systems-lab.edu",
            source_type="academic",
            extracted_content="Independent cluster runs confirmed lower active compute FLOPs, but contradicted zero-overhead routing claims.",
            is_accessible=True,
        )
        src4 = ResearchSource(
            id=UUID(s4_id),
            session_id=session_uuid,
            title="Secondary Tech Summary",
            url="https://techsummary.example.com/post",
            domain="techsummary.example.com",
            source_type="web",
            extracted_content="Some teams report partial adoption benefits in narrow workflows.",
            is_accessible=True,
        )
        db.add_all([src1, src2, src3, src4])
        db.flush()

        finding = ResearchFinding(
            session_id=session_uuid,
            source_id=UUID(s1_id),
            finding_text="Findings on latency, routing overhead, and unsupported claims.",
            topic="Benchmarks",
        )
        db.add(finding)
        db.commit()
        finding_id = str(finding.id)

    async def responder(*, contents: str = "", config: object = None, **kwargs: object):
        schema = getattr(config, "response_schema", None)
        usage = SimpleNamespace(prompt_token_count=30, candidates_token_count=40, total_token_count=70)
        if schema is ClaimExtractionLLMOutput:
            parsed = ClaimExtractionLLMOutput(
                claims=[
                    ClaimSchema(
                        claim_id="cl-supported",
                        claim_text="Sparse routing lowers active inference latency across tasks.",
                        finding_id=finding_id,
                        source_ids=[s1_id, s3_id],
                    ),
                    ClaimSchema(
                        claim_id="cl-contradicted",
                        claim_text="Sparse routing introduces zero coordination overhead.",
                        finding_id=finding_id,
                        source_ids=[s3_id],
                    ),
                    ClaimSchema(
                        claim_id="cl-partial",
                        claim_text="Teams see broad universal adoption benefits across every workflow.",
                        finding_id=finding_id,
                        source_ids=[s4_id],
                    ),
                    ClaimSchema(
                        claim_id="cl-insufficient",
                        claim_text="Hardware vendors guarantee 99% cost savings by 2028.",
                        finding_id=finding_id,
                        source_ids=[],
                    ),
                ]
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        if schema is EvidenceMatchLLMOutput:
            parsed = EvidenceMatchLLMOutput(
                matches=[
                    EvidenceMatchLLMItem(
                        claim_id="cl-supported",
                        passages=[
                            EvidencePassage(
                                source_id=s1_id,
                                url="https://arxiv.org/abs/2601.1000",
                                title="Primary Benchmark Paper",
                                domain="arxiv.org",
                                stance="supporting",
                                evidence_excerpt="Measured 38% lower inference latency across 12 tasks.",
                                semantic_relevance=0.92,
                                is_direct_evidence=True,
                            ),
                            EvidencePassage(
                                source_id=s2_id,  # Syndicated duplicate of s1 -> must NOT double-count!
                                url="https://mirror.example.org/reprint",
                                title="Syndicated Copy of Primary Paper",
                                domain="mirror.example.org",
                                stance="supporting",
                                evidence_excerpt="Measured 38% lower inference latency across 12 tasks.",
                                semantic_relevance=0.90,
                                is_direct_evidence=True,
                            ),
                            EvidencePassage(
                                source_id=s3_id,
                                url="https://systems-lab.edu/eval",
                                title="Independent Systems Study",
                                domain="systems-lab.edu",
                                stance="supporting",
                                evidence_excerpt="Independent runs confirmed lower active compute.",
                                semantic_relevance=0.85,
                                is_direct_evidence=True,
                            ),
                        ],
                    ),
                    EvidenceMatchLLMItem(
                        claim_id="cl-contradicted",
                        passages=[
                            EvidencePassage(
                                source_id=s3_id,
                                url="https://systems-lab.edu/eval",
                                title="Independent Systems Study",
                                domain="systems-lab.edu",
                                stance="contradicting",
                                evidence_excerpt="Contradicted zero-overhead routing claims.",
                                semantic_relevance=0.88,
                                is_direct_evidence=True,
                            )
                        ],
                    ),
                    EvidenceMatchLLMItem(
                        claim_id="cl-partial",
                        passages=[
                            EvidencePassage(
                                source_id=s4_id,
                                url="https://techsummary.example.com/post",
                                title="Secondary Tech Summary",
                                domain="techsummary.example.com",
                                stance="supporting",
                                evidence_excerpt="Some teams report partial adoption benefits in narrow workflows.",
                                semantic_relevance=0.55,
                                is_direct_evidence=False,
                            )
                        ],
                    ),
                    EvidenceMatchLLMItem(claim_id="cl-insufficient", passages=[]),
                ]
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        raise AssertionError(f"Unexpected schema {schema}")

    verifier = VerificationService(_make_llm_mock(responder))
    sources_input = [
        {
            "id": s1_id,
            "title": "Primary Benchmark Paper",
            "url": "https://arxiv.org/abs/2601.1000",
            "domain": "arxiv.org",
            "publisher": "arXiv",
            "published_date": datetime(2026, 3, 10, tzinfo=UTC),
            "source_type": "academic",
            "extracted_content": "Benchmark evaluation measured 38% lower inference latency across 12 tasks with 84% accuracy.",
            "is_accessible": True,
        },
        {
            "id": s2_id,
            "title": "Syndicated Copy of Primary Paper",
            "url": "https://mirror.example.org/reprint",
            "domain": "mirror.example.org",
            "source_type": "web",
            "extracted_content": "Benchmark evaluation measured 38% lower inference latency across 12 tasks with 84% accuracy.",
            "is_accessible": True,
        },
        {
            "id": s3_id,
            "title": "Independent Systems Study",
            "url": "https://systems-lab.edu/eval",
            "domain": "systems-lab.edu",
            "source_type": "academic",
            "extracted_content": "Independent cluster runs confirmed lower active compute FLOPs, but contradicted zero-overhead routing claims.",
            "is_accessible": True,
        },
        {
            "id": s4_id,
            "title": "Secondary Tech Summary",
            "url": "https://techsummary.example.com/post",
            "domain": "techsummary.example.com",
            "source_type": "web",
            "extracted_content": "Some teams report partial adoption benefits in narrow workflows.",
            "is_accessible": True,
        },
    ]
    findings_input = [
        {
            "id": finding_id,
            "topic": "Benchmarks",
            "finding_text": "Findings on latency, routing overhead, and cost.",
            "supporting_source_ids": [s1_id, s3_id, s4_id],
        }
    ]

    with session_factory_fixture() as db:
        round1 = await verifier.verify_session(
            db,
            session_id=session_uuid,
            research_query="sparse routing inference latency benchmarks",
            findings=findings_input,
            sources=sources_input,
        )
        # Round 2 preserves Round 1 history with is_latest=False
        round2 = await verifier.verify_session(
            db,
            session_id=session_uuid,
            research_query="sparse routing inference latency benchmarks",
            findings=findings_input,
            sources=sources_input,
        )

    by_text = {c.claim_text: c for c in round2.claims}
    supported = by_text["Sparse routing lowers active inference latency across tasks."]
    assert supported.verification_status == "supported"
    # s1 + s2 (syndicated) + s3 -> only 2 independent groups, NOT 3!
    assert supported.independent_source_count == 2
    assert by_text["Sparse routing introduces zero coordination overhead."].verification_status == "contradicted"
    assert by_text["Teams see broad universal adoption benefits across every workflow."].verification_status == "partially_supported"
    assert by_text["Hardware vendors guarantee 99% cost savings by 2028."].verification_status == "insufficient_evidence"

    # 3 of 4 claims have traceable sources -> 75.0% citation coverage
    assert round1.metrics.total_claims_extracted == 4
    assert round2.metrics.citation_coverage_percentage == 75.0
    assert round2.metrics.independent_source_count == 3  # s2 excluded as syndicated duplicate
    assert len(round2.research_gaps) == 2

    # Verify DB history preserved across both evaluation rounds
    with session_factory_fixture() as db:
        all_rows = db.execute(
            select(VerifiedClaim).where(VerifiedClaim.session_id == session_uuid)
        ).scalars().all()
        assert len(all_rows) == 8
        assert sum(1 for r in all_rows if r.is_latest) == 4
        assert sum(1 for r in all_rows if not r.is_latest) == 4

    # Verify API endpoints return accurate verification, sources, and citations
    test_app = create_app(
        Settings(app_env="test"),
        session_factory_override=session_factory_fixture,
    )
    with TestClient(test_app) as client:
        v_res = client.get(f"/api/v1/research/{session_uuid}/verification")
        assert v_res.status_code == 200
        assert v_res.json()["summary"]["citation_coverage_percentage"] == 75.0
        assert len(v_res.json()["claims"]) == 4

        s_res = client.get(f"/api/v1/research/{session_uuid}/sources")
        assert s_res.status_code == 200
        assert s_res.json()["total_sources"] == 4
        assert any(
            item["credibility_status"] == "syndicated_copy" for item in s_res.json()["sources"]
        )

        c_res = client.get(f"/api/v1/research/{session_uuid}/citations")
        assert c_res.status_code == 200
        assert c_res.json()["total_citations"] == 4
        assert "[1] Primary Benchmark Paper — arXiv — 2026-03-10 — https://arxiv.org/abs/2601.1000" in c_res.json()["citations"][0]["formatted_citation"]

        # Missing session returns 404
        missing_res = client.get(f"/api/v1/research/{uuid4()}/verification")
        assert missing_res.status_code == 404


def test_citation_formatting_omits_missing_metadata_and_rejects_missing_sources() -> None:
    formatted = format_citation_string(
        citation_number=1,
        title="Sparse Transformers Overview",
        publisher=None,
        published_date=None,
        url="https://example.org/paper",
    )
    assert formatted == "[1] Sparse Transformers Overview — https://example.org/paper"

    svc = CitationService()
    sid = str(uuid4())
    with pytest.raises(CitationMappingError):
        svc.build_citations(
            sources=[{"id": sid, "title": "Valid Source", "url": "https://example.org"}],
            claims=[
                {
                    "claim_id": "c1",
                    "supporting_sources": [{"source_id": str(uuid4())}],
                }
            ],
            strict=True,
        )


async def test_evidence_matcher_handles_inaccessible_sources_as_unverified() -> None:
    matcher = EvidenceMatchingService(_make_llm_mock(AsyncMock()))
    matches, _ = await matcher.match_claims(
        claims=[ClaimSchema(claim_id="c1", claim_text="Some factual claim.")],
        sources=[
            {
                "id": str(uuid4()),
                "title": "Blocked Page",
                "url": "https://blocked.example.com",
                "domain": "blocked.example.com",
                "extracted_content": "",
                "snippet": "",
                "is_accessible": False,
            }
        ],
    )
    assert len(matches) == 1
    assert matches[0].sources_evaluated_count == 0
