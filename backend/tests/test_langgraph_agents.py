"""Unit and integration tests for individual LangGraph agents, supervisor routing, checkpointing, and API."""

import asyncio
from collections.abc import Generator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.agents import (
    AgentRuntimeContext,
    build_research_graph,
    route_after_supervisor,
)
from app.agents.nodes import (
    build_analysis_node,
    build_planner_node,
    build_report_node,
    build_research_node,
    build_verification_node,
)
from app.agents.schemas import (
    AnalysisAgentOutput,
    AnalyzedFindingItem,
    EvidenceCitation,
    PlannedTaskItem,
    PlannerAgentOutput,
    ReportAgentOutput,
    ReportComparisonItem,
    ReportTopicSection,
    SourceComparisonItem,
    TopicAnalysisGroup,
    VerificationAgentOutput,
    VerifiedClaimItem,
)
from app.agents.supervisor import build_supervisor_node
from app.core.config import Settings
from app.db.base import Base
from app.db.models import (
    AgentExecution,
    ResearchFinding,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    ResearchTask,
    VerifiedClaim,
)
from app.main import create_app
from app.services.llm import GeminiClient, LLMService
from app.services.verification.schemas import (
    ClaimExtractionLLMOutput,
    ClaimSchema,
    EvidenceMatchLLMItem,
    EvidenceMatchLLMOutput,
    EvidencePassage,
)
from app.services.research import (
    ContentExtractionService,
    SourceManagementService,
    TavilyClientWrapper,
    WebSearchService,
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


pytestmark = pytest.mark.anyio


@pytest.fixture
def session_factory_fixture(tmp_path: Path) -> Generator[sessionmaker[Session], None, None]:
    db_path = tmp_path / "test_agents.db"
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


def _create_session(factory: sessionmaker[Session], query: str = "Latest developments in Generative AI") -> str:
    with factory() as db:
        s = ResearchSession(
            title=query,
            research_query=query,
            status="pending",
            research_depth="standard",
        )
        db.add(s)
        db.commit()
        db.refresh(s)
        return str(s.id)


def _make_mock_llm_service(*, include_gaps_first_round: bool = False) -> LLMService:
    call_counter = {"analysis": 0}

    async def fake_generate_content(*, contents: str = "", config: object = None, **kwargs: object):
        schema = getattr(config, "response_schema", None)
        prompt = contents
        usage = SimpleNamespace(prompt_token_count=40, candidates_token_count=60, total_token_count=100)

        if schema is PlannerAgentOutput:
            parsed = PlannerAgentOutput(
                research_title="Generative AI Developments 2026",
                research_objective="Evaluate recent advances, limitations, and future opportunities in Generative AI.",
                research_questions=[
                    "What are the major architectural improvements in GenAI?",
                    "What limitations persist in reasoning and reliability?",
                ],
                subtopics=["Model Architectures", "Limitations & Reliability"],
                research_methodology="Concurrent multi-query web search, extraction, synthesis, and cross-source verification.",
                tasks=[
                    PlannedTaskItem(
                        title="Architecture Advances",
                        description="Search recent multimodal and MoE architectures.",
                        search_queries=["generative AI MoE multimodal 2026"],
                        priority=1,
                    ),
                    PlannedTaskItem(
                        title="Architecture Advances",  # Duplicate title should be deduplicated
                        description="Duplicate task that planner must drop.",
                        search_queries=["duplicate query"],
                        priority=2,
                    ),
                    PlannedTaskItem(
                        title="Reliability & Hallucinations",
                        description="Examine verification, grounding, and inference costs.",
                        search_queries=["generative AI hallucination verification limitations"],
                        priority=2,
                    ),
                ],
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        if schema is AnalysisAgentOutput:
            call_counter["analysis"] += 1
            # Extract valid source IDs from prompt line
            source_ids: list[str] = []
            for line in prompt.splitlines():
                if line.startswith("Source ID: "):
                    source_ids.append(line.replace("Source ID: ", "").strip())

            gaps = ["Missing enterprise cost benchmarks"] if (include_gaps_first_round and call_counter["analysis"] == 1) else []
            parsed = AnalysisAgentOutput(
                batch_summary="Collected sources highlight sparse MoE scaling and ongoing grounding gaps.",
                findings=[
                    AnalyzedFindingItem(
                        topic="Model Architectures",
                        finding_text="Sparse Mixture-of-Experts routing lowers active FLOPs per token.",
                        supporting_source_ids=source_ids[:2] or ["nonexistent-id"],
                        relevance_score=0.92,
                        confidence_score=0.88,
                    )
                ],
                topic_groups=[
                    TopicAnalysisGroup(
                        topic="Model Architectures",
                        synthesis="MoE and test-time scaling improve efficiency.",
                        trends_and_patterns=["Sparse routing adoption"],
                        supporting_source_ids=source_ids[:1],
                    )
                ],
                comparisons_and_contradictions=[
                    SourceComparisonItem(
                        dimension="Compute Cost",
                        comparison_notes="Training VRAM is higher for MoE, while per-token inference FLOPs are lower.",
                        is_contradiction=False,
                        source_ids=source_ids[:2],
                    )
                ],
                knowledge_gaps=gaps,
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        if schema is ClaimExtractionLLMOutput:
            finding_id = None
            source_ids: list[str] = []
            for line in prompt.splitlines():
                if line.startswith("finding_id="):
                    finding_id = line.split("finding_id=", 1)[1].split(" |", 1)[0].strip()
                    if "source_ids=" in line:
                        raw_list = line.split("source_ids=", 1)[1].strip()
                        source_ids = [
                            s.strip().strip("'\"")
                            for s in raw_list.strip("[]").split(",")
                            if s.strip().strip("'\"")
                        ]
                    break
            parsed = ClaimExtractionLLMOutput(
                claims=[
                    ClaimSchema(
                        claim_id="claim-1",
                        claim_text="Sparse MoE reduces active compute per generated token.",
                        finding_id=finding_id,
                        source_ids=source_ids,
                        is_compound_split=False,
                    ),
                    ClaimSchema(
                        claim_id="claim-2",
                        claim_text="Unbacked speculative claim without collected evidence.",
                        finding_id=finding_id,
                        source_ids=[],
                        is_compound_split=False,
                    ),
                ]
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        if schema is EvidenceMatchLLMOutput:
            source_entries: list[tuple[str, str, str]] = []
            for line in prompt.splitlines():
                if line.startswith("source_id="):
                    sid = line.split("source_id=", 1)[1].split(" |", 1)[0].strip()
                    title = line.split("title=", 1)[1].split(" |", 1)[0].strip()
                    domain = line.split("domain=", 1)[1].split(" |", 1)[0].strip()
                    url = line.split("url=", 1)[1].strip()
                    source_entries.append((sid, url, f"{title}|{domain}"))
            passages = [
                EvidencePassage(
                    source_id=sid,
                    url=url,
                    title=meta.split("|", 1)[0],
                    domain=meta.split("|", 1)[1],
                    stance="supporting",
                    evidence_excerpt="Direct benchmark evidence from collected source.",
                    semantic_relevance=0.9,
                    is_direct_evidence=True,
                )
                for sid, url, meta in source_entries[:2]
            ]
            parsed = EvidenceMatchLLMOutput(
                matches=[
                    EvidenceMatchLLMItem(claim_id="claim-1", passages=passages),
                    EvidenceMatchLLMItem(claim_id="claim-2", passages=[]),
                ]
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        if schema is VerificationAgentOutput:
            source_entries: list[tuple[str, str]] = []
            current_id = ""
            for line in prompt.splitlines():
                if line.startswith("Source ID: "):
                    current_id = line.replace("Source ID: ", "").strip()
                elif "URL: " in line and current_id:
                    url_part = line.split("URL: ", 1)[1].split(" |", 1)[0].strip()
                    source_entries.append((current_id, url_part))
                    current_id = ""

            ev_list = [
                EvidenceCitation(
                    source_id=sid,
                    url=url,
                    stance="supporting",
                    evidence_excerpt="Direct benchmark evidence from collected source.",
                )
                for sid, url in source_entries[:2]
            ]
            parsed = VerificationAgentOutput(
                claims=[
                    VerifiedClaimItem(
                        claim_text="Sparse MoE reduces active compute per generated token.",
                        verification_status="supported",
                        confidence_score=0.9,
                        supporting_sources=ev_list,
                        contradicting_sources=[],
                        verification_notes="Corroborated across collected sources.",
                    ),
                    VerifiedClaimItem(
                        claim_text="Unbacked speculative claim without collected evidence.",
                        verification_status="supported",  # Guardrail must downgrade this!
                        confidence_score=0.85,
                        supporting_sources=[],
                        contradicting_sources=[],
                        verification_notes="No source link supplied.",
                    ),
                ],
                overall_verification_notes="Primary claims grounded; speculative claim downgraded.",
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        if schema is ReportAgentOutput:
            source_ids: list[str] = []
            for line in prompt.splitlines():
                if line.startswith("- source_id="):
                    sid = line.split("- source_id=", 1)[1].split(" |", 1)[0].strip()
                    source_ids.append(sid)

            parsed = ReportAgentOutput(
                research_title="Generative AI Developments 2026",
                executive_summary="Generative AI has shifted toward sparse MoE routing and test-time compute, while factual verification remains essential.",
                research_objectives="Evaluate architectural advances, limitations, and verification requirements.",
                research_methodology="LangGraph multi-agent search, extraction, synthesis, and cross-source verification.",
                background_and_context="Foundation models continue evolving across multimodal and reasoning tasks.",
                detailed_findings=["Sparse MoE reduces active FLOPs per token across benchmarks."],
                topic_wise_analysis=[
                    ReportTopicSection(
                        topic="Model Architectures",
                        summary="Sparse MoE improves efficiency over dense baselines.",
                        key_insights=["Lower per-token FLOPs"],
                        cited_source_ids=source_ids + ["fabricated-id-999"],
                    )
                ],
                comparison_of_findings=[
                    ReportComparisonItem(
                        dimension="Inference vs Memory",
                        comparison_summary="MoE reduces FLOPs while requiring higher VRAM.",
                        cited_source_ids=source_ids[:1],
                    )
                ],
                conflicting_information=["Benchmarks vary by quantization and batch size."],
                verified_and_unverified_claims=["MoE compute claim supported; speculative claims flagged unverified."],
                limitations=["Limited independent enterprise cost telemetry."],
                knowledge_gaps=["Long-term production latency studies."],
                conclusion="Evidence supports hybrid sparse architectures paired with automated verification.",
                references=[],
            )
            return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed, candidates=[], usage_metadata=usage)

        raise AssertionError(f"Unexpected schema: {schema}")

    sdk_client = MagicMock()
    sdk_client.aio.models.generate_content = AsyncMock(side_effect=fake_generate_content)
    sdk_client.aio.aclose = AsyncMock()
    sdk_client.close = MagicMock()
    return LLMService(GeminiClient(Settings(app_env="test"), sdk_client=sdk_client))


def _make_mock_tavily_services(cfg: Settings) -> tuple[WebSearchService, ContentExtractionService]:
    search_mock = AsyncMock(
        side_effect=[
            {
                "results": [
                    {
                        "title": "Sparse MoE Scaling Paper",
                        "url": "https://arxiv.org/abs/2601.00001",
                        "content": "MoE lowers active token compute.",
                        "raw_content": "Detailed arXiv benchmark results on sparse routing.",
                        "score": 0.95,
                    },
                    {
                        "title": "Duplicate Tracking URL",
                        "url": "https://arxiv.org/abs/2601.00001?utm_source=test",
                        "content": "Duplicate",
                        "score": 0.80,
                    },
                ]
            },
            {
                "results": [
                    {
                        "title": "Grounding & Verification Study",
                        "url": "https://deepmind.google/research/grounding-2026",
                        "content": "Verification reduces ungrounded claims.",
                        "raw_content": "Empirical study on claim verification and reliability.",
                        "score": 0.91,
                    }
                ]
            },
            {
                "results": [
                    {
                        "title": "Enterprise AI Cost Analysis",
                        "url": "https://engineering.example.org/ai-cost-2026",
                        "content": "Follow-up benchmark cost data.",
                        "raw_content": "Enterprise inference cost breakdown.",
                        "score": 0.89,
                    }
                ]
            },
        ]
    )
    sdk = MagicMock()
    sdk.search = search_mock
    sdk.extract = AsyncMock(return_value={"results": [], "failed_results": []})
    wrapper = TavilyClientWrapper(cfg, sdk_client=sdk)
    return WebSearchService(wrapper, cfg), ContentExtractionService(wrapper, cfg)


async def test_individual_agent_nodes_and_db_persistence(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    cfg = Settings(
        app_env="test",
        agent_quality_threshold=0.70,
        report_storage_dir=tmp_path / "reports",
    )
    session_id = _create_session(session_factory_fixture)
    search_svc, extract_svc = _make_mock_tavily_services(cfg)

    ctx = AgentRuntimeContext(
        settings=cfg,
        session_factory=session_factory_fixture,
        llm_service=_make_mock_llm_service(),
        search_service=search_svc,
        extraction_service=extract_svc,
        source_service=SourceManagementService(),
    )

    state: dict = {
        "session_id": session_id,
        "research_query": "Latest developments in Generative AI",
        "research_depth": "standard",
        "maximum_iterations": 2,
        "maximum_tasks": 5,
        "maximum_queries": 10,
    }

    # 1. Planner creates deduplicated tasks
    plan_out = await build_planner_node(ctx)(state)  # type: ignore[arg-type]
    assert len(plan_out["research_tasks"]) == 2
    state.update(plan_out)

    # 2. Research collects mocked results & deduplicates URLs
    res_out = await build_research_node(ctx)(state)  # type: ignore[arg-type]
    assert len(res_out["collected_sources"]) == 2
    state["collected_sources"] = res_out["collected_sources"]
    state["research_tasks"] = res_out["research_tasks"]
    state["iteration_count"] = res_out["iteration_count"]
    state["search_queries"] = state["search_queries"] + res_out["search_queries"]

    # 3. Analysis produces source-linked findings
    ana_out = await build_analysis_node(ctx)(state)  # type: ignore[arg-type]
    assert len(ana_out["research_findings"]) == 1
    assert ana_out["research_findings"][0]["supporting_source_ids"]
    state["research_findings"] = ana_out["research_findings"]
    state["analyzed_findings"] = ana_out["analyzed_findings"]
    state["knowledge_gaps"] = ana_out["knowledge_gaps"]

    # 4. Verification identifies unsupported claims cleanly
    ver_out = await build_verification_node(ctx)(state)  # type: ignore[arg-type]
    statuses = [c["verification_status"] for c in ver_out["verified_claims"]]
    assert "supported" in statuses
    assert "unverified" in statuses or "insufficient_evidence" in statuses
    state["verified_claims"] = ver_out["verified_claims"]

    # 5. Supervisor routes to report when quality is sufficient or unverified handled
    # Verify conditional routing helper directly
    assert (
        route_after_supervisor(
            {
                "supervisor_decision": "research",
                "iteration_count": 1,
                "maximum_iterations": 2,
                "research_tasks": [{"id": "t3", "status": "pending"}],
            }
        )
        == "research"
    )
    assert (
        route_after_supervisor(
            {
                "supervisor_decision": "research",
                "iteration_count": 2,
                "maximum_iterations": 2,
                "research_tasks": [{"id": "t3", "status": "pending"}],
            }
        )
        == "report"
    )

    # 6. Report stops at awaiting_approval and strips fabricated IDs
    rep_out = await build_report_node(ctx)(state)  # type: ignore[arg-type]
    assert rep_out["approval_status"] == "awaiting_approval"
    cited = rep_out["final_report"]["topic_wise_analysis"][0]["cited_source_ids"]
    assert "fabricated-id-999" not in cited

    with session_factory_fixture() as db:
        db_session = db.execute(
            select(ResearchSession).where(ResearchSession.id == UUID(session_id))
        ).scalar_one()
        assert db_session.status == "awaiting_approval"
        assert len(db.execute(select(ResearchTask)).scalars().all()) == 2
        assert len(db.execute(select(ResearchSource)).scalars().all()) == 2
        assert len(db.execute(select(ResearchFinding)).scalars().all()) == 1
        assert len(db.execute(select(VerifiedClaim)).scalars().all()) == 2
        reports = db.execute(select(ResearchReport)).scalars().all()
        assert len(reports) == 1
        assert reports[0].pdf_path is not None
        assert reports[0].status == "awaiting_approval"
        assert len(db.execute(select(AgentExecution)).scalars().all()) >= 5


async def test_full_graph_supervisor_loop_iteration_limit_and_checkpoint_recovery(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    cfg = Settings(
        app_env="test",
        agent_quality_threshold=0.80,
        report_storage_dir=tmp_path / "reports",
    )
    session_id = _create_session(session_factory_fixture)
    search_svc, extract_svc = _make_mock_tavily_services(cfg)
    checkpointer = MemorySaver()

    ctx = AgentRuntimeContext(
        settings=cfg,
        session_factory=session_factory_fixture,
        llm_service=_make_mock_llm_service(include_gaps_first_round=True),
        search_service=search_svc,
        extraction_service=extract_svc,
        source_service=SourceManagementService(),
    )
    graph = build_research_graph(ctx, checkpointer)
    config = {"configurable": {"thread_id": session_id}}

    final_state = await graph.ainvoke(
        {
            "session_id": session_id,
            "research_query": "Latest developments in Generative AI",
            "research_depth": "standard",
            "maximum_iterations": 2,
            "maximum_tasks": 5,
            "maximum_queries": 12,
        },
        config=config,
    )

    # Supervisor looped once because of gap on round 1, then stopped at iteration 2
    assert final_state["iteration_count"] == 2
    assert len(final_state["collected_sources"]) == 3
    assert final_state["approval_status"] == "awaiting_approval"

    # Verify checkpointer preserved full graph snapshot for recovery/inspection
    snapshot = await graph.aget_state(config)
    assert snapshot.values["session_id"] == session_id
    assert snapshot.values["approval_status"] == "awaiting_approval"
    assert len(snapshot.values["execution_logs"]) >= 6


async def test_failed_agent_execution_is_recorded(
    session_factory_fixture: sessionmaker[Session],
) -> None:
    cfg = Settings(app_env="test")
    session_id = _create_session(session_factory_fixture)

    failing_llm = MagicMock()
    failing_llm.generate_with_system_instruction = AsyncMock(
        side_effect=RuntimeError("Simulated Gemini failure")
    )
    search_svc, extract_svc = _make_mock_tavily_services(cfg)
    ctx = AgentRuntimeContext(
        settings=cfg,
        session_factory=session_factory_fixture,
        llm_service=failing_llm,
        search_service=search_svc,
        extraction_service=extract_svc,
        source_service=SourceManagementService(),
    )

    with pytest.raises(RuntimeError, match="Simulated Gemini failure"):
        await build_planner_node(ctx)(
            {
                "session_id": session_id,
                "research_query": "Test error logging",
                "research_depth": "quick",
            }  # type: ignore[arg-type]
        )

    with session_factory_fixture() as db:
        exec_row = db.execute(
            select(AgentExecution).where(AgentExecution.session_id == UUID(session_id))
        ).scalar_one()
        assert exec_row.agent_name == "planner"
        assert exec_row.status == "failed"
        assert "Simulated Gemini failure" in (exec_row.error_message or "")


def test_agent_api_start_and_status_polling(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    cfg = Settings(app_env="development", report_storage_dir=tmp_path / "reports")
    search_svc, extract_svc = _make_mock_tavily_services(cfg)
    test_app = create_app(
        cfg,
        session_factory_override=session_factory_fixture,
        llm_service_override=_make_mock_llm_service(),
        search_service_override=search_svc,
        extraction_service_override=extract_svc,
        force_memory_checkpointer=True,
    )

    with TestClient(test_app) as client:
        start_res = client.post(
            "/api/v1/agent/research",
            json={
                "research_query": "Latest developments in Generative AI",
                "research_depth": "comprehensive",
            },
        )
        assert start_res.status_code == 202
        payload = start_res.json()
        session_id = payload["session_id"]
        assert payload["research_depth"] == "comprehensive"

        # Poll until workflow finishes at awaiting_approval
        status_data = {}
        for _ in range(40):
            status_res = client.get(f"/api/v1/agent/research/{session_id}")
            assert status_res.status_code == 200
            status_data = status_res.json()
            if status_data["status"] == "awaiting_approval":
                break
            import time

            time.sleep(0.05)

        assert status_data["status"] == "awaiting_approval"
        assert status_data["has_draft_report"] is True
        assert status_data["sources_count"] == 3
        assert status_data["verified_claims_count"] == 2
        assert status_data["approval_status"] == "awaiting_approval"
