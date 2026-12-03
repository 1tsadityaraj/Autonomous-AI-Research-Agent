"""End-to-end integration tests for backend-frontend APIs, review workflow, analytics, and error states."""

from collections.abc import Generator
from pathlib import Path
import time
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.models import ResearchSession
from app.main import create_app
from app.services.research import (
    ContentExtractionService,
    TavilyClientWrapper,
    WebSearchService,
)
from tests.test_langgraph_agents import _make_mock_llm_service


@pytest.fixture
def session_factory_fixture(tmp_path: Path) -> Generator[sessionmaker[Session], None, None]:
    db_path = tmp_path / "test_integration.db"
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


def _make_repeatable_tavily_services(
    cfg: Settings,
) -> tuple[WebSearchService, ContentExtractionService]:
    async def fake_search(*args: object, **kwargs: object) -> dict:
        return {
            "results": [
                {
                    "title": "Sparse MoE Scaling Paper",
                    "url": "https://arxiv.org/abs/2601.00001",
                    "content": "MoE lowers active token compute.",
                    "raw_content": "Detailed arXiv benchmark results on sparse routing.",
                    "score": 0.95,
                },
                {
                    "title": "Grounding & Verification Study",
                    "url": "https://deepmind.google/research/grounding-2026",
                    "content": "Verification reduces ungrounded claims.",
                    "raw_content": "Empirical study on claim verification and reliability.",
                    "score": 0.91,
                },
                {
                    "title": "Enterprise AI Cost Analysis",
                    "url": "https://engineering.example.org/ai-cost-2026",
                    "content": "Follow-up benchmark cost data.",
                    "raw_content": "Enterprise inference cost breakdown.",
                    "score": 0.89,
                },
            ]
        }

    async def fake_extract(*args: object, **kwargs: object) -> dict:
        return {
            "results": [
                {
                    "url": "https://arxiv.org/abs/2601.00001",
                    "raw_content": "Extracted arXiv benchmark content on sparse routing and scaling.",
                }
            ],
            "failed_results": [],
        }

    raw_client = MagicMock()
    raw_client.search = AsyncMock(side_effect=fake_search)
    raw_client.extract = AsyncMock(side_effect=fake_extract)
    wrapper = TavilyClientWrapper(cfg, sdk_client=raw_client)
    return WebSearchService(wrapper, cfg), ContentExtractionService(wrapper, cfg)


def _make_client_app(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
    *,
    llm_service_override: object | None = None,
):
    cfg = Settings(
        app_env="development",
        report_storage_dir=tmp_path / "reports",
        frontend_url="http://localhost:5173",
    )
    search_svc, extract_svc = _make_repeatable_tavily_services(cfg)
    return create_app(
        cfg,
        session_factory_override=session_factory_fixture,
        llm_service_override=llm_service_override or _make_mock_llm_service(),
        search_service_override=search_svc,
        extraction_service_override=extract_svc,
        force_memory_checkpointer=True,
    )


def _wait_until_awaiting_approval(client: TestClient, session_id: str) -> dict:
    last_payload: dict = {}
    for _ in range(50):
        res = client.get(f"/api/v1/agent/research/{session_id}")
        assert res.status_code == 200
        last_payload = res.json()
        if last_payload["status"] in {"awaiting_approval", "failed", "completed"}:
            return last_payload
        time.sleep(0.05)
    pytest.fail(f"Session {session_id} did not reach awaiting_approval: {last_payload}")


def test_empty_workspace_endpoints_and_cors_headers(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Scenario 16 & CORS: empty history/reports/reviews/analytics return valid empty payloads and strict CORS."""
    test_app = _make_client_app(session_factory_fixture, tmp_path)
    with TestClient(test_app) as client:
        sessions_res = client.get(
            "/api/v1/research/sessions",
            headers={"Origin": "http://localhost:5173"},
        )
        assert sessions_res.status_code == 200
        assert sessions_res.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert "Content-Disposition" in (
            sessions_res.headers.get("access-control-expose-headers") or ""
        )
        data = sessions_res.json()
        assert data["total"] == 0
        assert data["sessions"] == []
        assert data["summary"]["total_sessions"] == 0

        pending_res = client.get("/api/v1/reviews/pending")
        assert pending_res.status_code == 200
        assert pending_res.json()["total"] == 0

        reports_res = client.get("/api/v1/reports")
        assert reports_res.status_code == 200
        assert reports_res.json()["total"] == 0

        analytics_res = client.get("/api/v1/analytics/summary")
        assert analytics_res.status_code == 200
        assert analytics_res.json()["kpis"]["total_sessions"] == 0
        assert analytics_res.json()["kpis"]["completion_rate"] == 0.0


def test_complete_end_to_end_research_review_approve_and_pdf_download(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Scenarios 1-8, 11: create -> poll -> tasks/findings/executions/sources/claims -> PDF -> approve -> analytics."""
    test_app = _make_client_app(session_factory_fixture, tmp_path)
    with TestClient(test_app) as client:
        # 1. Start research session
        create_res = client.post(
            "/api/v1/agent/research",
            json={
                "title": "Integration Test Research",
                "research_query": "Latest developments in Large Language Model reasoning and verification",
                "research_depth": "standard",
            },
        )
        assert create_res.status_code == 202
        session_id = create_res.json()["session_id"]

        # 2. Poll until paused at awaiting_approval
        status_payload = _wait_until_awaiting_approval(client, session_id)
        assert status_payload["status"] == "awaiting_approval"
        assert status_payload["has_draft_report"] is True
        assert status_payload["latest_report_id"] is not None
        assert status_payload["started_at"] is not None

        # 3. Tasks, findings, executions
        tasks_res = client.get(f"/api/v1/research/{session_id}/tasks")
        assert tasks_res.status_code == 200
        assert tasks_res.json()["total_tasks"] >= 1

        findings_res = client.get(f"/api/v1/research/{session_id}/findings")
        assert findings_res.status_code == 200
        assert findings_res.json()["total_findings"] >= 1

        execs_res = client.get(f"/api/v1/research/{session_id}/executions")
        assert execs_res.status_code == 200
        assert execs_res.json()["total_executions"] >= 5

        # 4 & 5. Sources, verification, citations
        sources_res = client.get(f"/api/v1/research/{session_id}/sources")
        assert sources_res.status_code == 200
        assert sources_res.json()["total_sources"] == 3

        ver_res = client.get(f"/api/v1/research/{session_id}/verification")
        assert ver_res.status_code == 200
        assert ver_res.json()["summary"]["total_claims_extracted"] >= 1

        cit_res = client.get(f"/api/v1/research/{session_id}/citations")
        assert cit_res.status_code == 200
        assert cit_res.json()["total_citations"] == 3

        # 6 & 7. Generate another PDF report version & download binary PDF
        gen_res = client.post(f"/api/v1/reports/{session_id}/generate")
        assert gen_res.status_code == 201
        report_id = gen_res.json()["id"]
        assert gen_res.json()["pdf_available"] is True

        reports_list = client.get("/api/v1/reports")
        assert reports_list.status_code == 200
        assert reports_list.json()["total"] >= 2

        dl_res = client.get(f"/api/v1/reports/{report_id}/download?session_id={session_id}")
        assert dl_res.status_code == 200
        assert dl_res.headers["content-type"] == "application/pdf"
        assert "filename=" in (dl_res.headers.get("content-disposition") or "")
        assert dl_res.content.startswith(b"%PDF")

        # 8 & 11. Pending queue, approve report, verify history & analytics update
        pending_res = client.get("/api/v1/reviews/pending")
        assert pending_res.status_code == 200
        assert pending_res.json()["total"] == 1

        approve_res = client.post(
            f"/api/v1/reviews/{session_id}/approve",
            json={"comments": "Verified citations and benchmarks."},
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["session_status"] == "completed"
        assert approve_res.json()["decision"] == "approved"

        # 14. Duplicate approval rejected with 409 Conflict
        dup_approve_res = client.post(
            f"/api/v1/reviews/{session_id}/approve",
            json={"comments": "Second approval attempt"},
        )
        assert dup_approve_res.status_code == 409

        # Review history persisted
        hist_res = client.get(f"/api/v1/reviews/{session_id}/history")
        assert hist_res.status_code == 200
        assert hist_res.json()["total"] == 1
        assert hist_res.json()["reviews"][0]["decision"] == "approved"

        # Pending queue now empty & sessions/analytics updated
        assert client.get("/api/v1/reviews/pending").json()["total"] == 0
        sessions_list = client.get("/api/v1/research/sessions?status=completed&search=Generative")
        assert sessions_list.status_code == 200
        assert sessions_list.json()["total"] == 1

        analytics = client.get("/api/v1/analytics/summary").json()
        assert analytics["kpis"]["completed_sessions"] == 1
        assert analytics["kpis"]["completion_rate"] == 100.0


def test_review_revision_and_rejection_workflows(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Scenarios 9, 10, 14: validation errors, revision request rerun, and report rejection."""
    test_app = _make_client_app(session_factory_fixture, tmp_path)
    with TestClient(test_app) as client:
        # Session A: Request Revision
        s_a = client.post(
            "/api/v1/agent/research",
            json={"research_query": "Solid-state battery electrolyte comparison study"},
        ).json()["session_id"]
        _wait_until_awaiting_approval(client, s_a)

        # Validation: short comment rejected (422)
        bad_revise = client.post(
            f"/api/v1/reviews/{s_a}/revise",
            json={"comments": "no", "trigger_rerun": False},
        )
        assert bad_revise.status_code == 422

        # Request revision without triggering rerun to assert exact intermediate status cleanly
        ok_revise = client.post(
            f"/api/v1/reviews/{s_a}/revise",
            json={
                "comments": "Expand quantitative cost comparison table with additional sources.",
                "trigger_rerun": False,
            },
        )
        assert ok_revise.status_code == 200
        assert ok_revise.json()["decision"] == "revision_requested"
        assert ok_revise.json()["session_status"] == "planning"
        assert ok_revise.json()["report_status"] == "revision_requested"

        # Session B: Reject Report
        s_b = client.post(
            "/api/v1/agent/research",
            json={"research_query": "Post-quantum cryptography migration benchmarks"},
        ).json()["session_id"]
        _wait_until_awaiting_approval(client, s_b)

        bad_reject = client.post(
            f"/api/v1/reviews/{s_b}/reject",
            json={"reason": "bad"},
        )
        assert bad_reject.status_code == 422

        ok_reject = client.post(
            f"/api/v1/reviews/{s_b}/reject",
            json={"reason": "Insufficient independent primary evidence for key claims."},
        )
        assert ok_reject.status_code == 200
        assert ok_reject.json()["decision"] == "rejected"
        assert ok_reject.json()["session_status"] == "cancelled"
        assert ok_reject.json()["report_status"] == "rejected"

        # Cannot revise a cancelled/rejected session
        invalid_trans = client.post(
            f"/api/v1/reviews/{s_b}/revise",
            json={"comments": "Try revising rejected session", "trigger_rerun": False},
        )
        assert invalid_trans.status_code == 409


def test_invalid_ids_and_failed_execution_handling(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Scenarios 12, 13, 15, 17: 404/422 invalid IDs and failed agent workflow reporting."""
    failing_llm = MagicMock()
    failing_llm.generate_with_system_instruction = AsyncMock(
        side_effect=RuntimeError("Simulated Gemini outage")
    )
    failing_llm.close = AsyncMock(return_value=None)

    test_app = _make_client_app(
        session_factory_fixture,
        tmp_path,
        llm_service_override=failing_llm,
    )
    with TestClient(test_app) as client:
        missing_uuid = str(uuid4())
        # Invalid UUID format -> 422; unknown UUID -> 404
        assert client.get("/api/v1/agent/research/not-a-uuid").status_code == 422
        assert client.get(f"/api/v1/agent/research/{missing_uuid}").status_code == 404
        assert client.get(f"/api/v1/reviews/{missing_uuid}").status_code == 404
        assert client.get(f"/api/v1/reports/{missing_uuid}").status_code == 404
        assert client.get(f"/api/v1/reports/{missing_uuid}/download").status_code == 404

        # Trigger failing workflow run
        res = client.post(
            "/api/v1/agent/research",
            json={"research_query": "Test failing multi-agent research run handling"},
        )
        assert res.status_code == 202
        sid = res.json()["session_id"]

        final = _wait_until_awaiting_approval(client, sid)
        assert final["status"] == "failed"
        assert "Simulated Gemini outage" in (final["error_message"] or "")

        execs = client.get(f"/api/v1/research/{sid}/executions").json()
        assert execs["executions"][0]["status"] == "failed"
