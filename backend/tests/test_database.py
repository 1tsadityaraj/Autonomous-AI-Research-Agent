"""Isolated database validation tests for ORM models, constraints, cascades, and schemas."""

from collections.abc import Generator
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base, ReviewDecision, SessionStatus, VerificationStatus
from app.db.models import (
    AgentExecution,
    HumanReview,
    ResearchFinding,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    ResearchTask,
    VerifiedClaim,
)
from app.db.session import verify_database_connection
from app.schemas import (
    ResearchReportResponse,
    ResearchSessionCreate,
    ResearchSessionResponse,
    ResearchSourceResponse,
    ResearchTaskResponse,
    VerifiedClaimResponse,
)


@pytest.fixture
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Create an isolated SQLite test database with foreign-key enforcement enabled."""
    db_path = tmp_path / "test_models.db"
    test_engine: Engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _enable_sqlite_fks(dbapi_conn: object, _: object) -> None:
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


def test_database_connection_and_table_creation(db_session: Session) -> None:
    assert verify_database_connection(db_session) is True

    inspector = inspect(db_session.get_bind())
    table_names = set(inspector.get_table_names())
    assert table_names == {
        "research_sessions",
        "research_tasks",
        "agent_executions",
        "research_sources",
        "research_findings",
        "verified_claims",
        "research_reports",
        "human_reviews",
    }


def test_model_creation_uuid_timestamps_relationships_and_schemas(db_session: Session) -> None:
    create_dto = ResearchSessionCreate(
        title="LLM Architectures 2026",
        research_query="Compare dense and Mixture-of-Experts LLM architectures.",
        research_depth="standard",
    )

    session_obj = ResearchSession(
        title=create_dto.title or "Untitled",
        research_query=create_dto.research_query,
        description="Architectural comparison study",
        status=SessionStatus.RESEARCHING.value,
        research_depth=create_dto.research_depth,
        total_tasks=1,
        completed_tasks=0,
    )
    db_session.add(session_obj)
    db_session.flush()

    assert isinstance(session_obj.id, UUID)
    assert session_obj.created_at is not None
    assert session_obj.updated_at is not None

    task = ResearchTask(
        session_id=session_obj.id,
        title="Compare sparse MoE vs dense transformers",
        description="Analyze compute FLOPs, VRAM, and routing overhead.",
        task_order=1,
        status="completed",
        assigned_agent="web_researcher",
    )
    source = ResearchSource(
        session_id=session_obj.id,
        title="Mixtral of Experts Paper",
        url="https://arxiv.org/abs/2401.04088",
        domain="arxiv.org",
        snippet="Sparse MoE routes each token to top-2 experts.",
        source_type="academic",
        credibility_status="high",
    )
    db_session.add_all([task, source])
    db_session.flush()

    execution = AgentExecution(
        session_id=session_obj.id,
        task_id=task.id,
        agent_name="web_researcher",
        status="completed",
        input_data={"query": "Mixtral sparse MoE"},
        output_data={"sources_found": 1},
        execution_time=1.42,
        tokens_used=450,
    )
    finding = ResearchFinding(
        session_id=session_obj.id,
        source_id=source.id,
        task_id=task.id,
        finding_text="Top-2 expert routing reduces active parameters per token.",
        topic="MoE Efficiency",
        relevance_score=0.95,
        confidence_score=0.9,
    )
    claim = VerifiedClaim(
        session_id=session_obj.id,
        claim_text="Sparse MoE reduces active FLOPs per token compared to equivalent dense models.",
        verification_status=VerificationStatus.SUPPORTED.value,
        confidence_score=0.91,
        supporting_sources=[{"source_id": str(source.id), "url": source.url}],
        contradicting_sources=[],
        verification_notes="Confirmed against primary arXiv source.",
    )
    report = ResearchReport(
        session_id=session_obj.id,
        title="LLM Architecture Report",
        executive_summary="Summary of dense and sparse MoE findings.",
        report_content={"sections": [{"heading": "Overview", "content": "..."}]},
        version=1,
        status="awaiting_approval",
    )
    db_session.add_all([execution, finding, claim, report])
    db_session.flush()

    review = HumanReview(
        session_id=session_obj.id,
        report_id=report.id,
        decision=ReviewDecision.APPROVED.value,
        reviewer_comments="Clear comparison and grounded citations.",
    )
    db_session.add(review)
    db_session.commit()
    db_session.refresh(session_obj)

    assert len(session_obj.tasks) == 1
    assert len(session_obj.agent_executions) == 1
    assert len(session_obj.sources) == 1
    assert len(session_obj.findings) == 1
    assert len(session_obj.verified_claims) == 1
    assert len(session_obj.reports) == 1
    assert len(session_obj.human_reviews) == 1
    assert len(report.human_reviews) == 1

    # Validate Pydantic v2 ORM serialization
    assert ResearchSessionResponse.model_validate(session_obj).id == session_obj.id
    assert ResearchTaskResponse.model_validate(task).session_id == session_obj.id
    assert ResearchSourceResponse.model_validate(source).domain == "arxiv.org"
    assert VerifiedClaimResponse.model_validate(claim).verification_status == VerificationStatus.SUPPORTED
    assert ResearchReportResponse.model_validate(report).version == 1


def test_unique_source_constraint_per_session(db_session: Session) -> None:
    s1 = ResearchSession(title="Session 1", research_query="Query 1")
    s2 = ResearchSession(title="Session 2", research_query="Query 2")
    db_session.add_all([s1, s2])
    db_session.flush()

    url = "https://arxiv.org/abs/2401.04088"
    db_session.add(
        ResearchSource(session_id=s1.id, title="Paper", url=url, domain="arxiv.org")
    )
    db_session.commit()

    # Same URL in a different session succeeds
    db_session.add(
        ResearchSource(session_id=s2.id, title="Paper", url=url, domain="arxiv.org")
    )
    db_session.commit()

    # Duplicate URL in the same session raises IntegrityError
    db_session.add(
        ResearchSource(session_id=s1.id, title="Duplicate Paper", url=url, domain="arxiv.org")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_foreign_key_and_safe_cascade_behavior(db_session: Session) -> None:
    session_obj = ResearchSession(title="Cascade Test", research_query="Check cascade rules")
    db_session.add(session_obj)
    db_session.flush()

    task = ResearchTask(
        session_id=session_obj.id,
        title="Subtask 1",
        description="Search benchmarks",
        task_order=1,
    )
    source = ResearchSource(
        session_id=session_obj.id,
        title="Source 1",
        url="https://example.org/doc",
        domain="example.org",
    )
    db_session.add_all([task, source])
    db_session.flush()

    execution = AgentExecution(
        session_id=session_obj.id,
        task_id=task.id,
        agent_name="planner",
        status="completed",
    )
    finding = ResearchFinding(
        session_id=session_obj.id,
        source_id=source.id,
        task_id=task.id,
        finding_text="Key insight",
        topic="Benchmarks",
    )
    report = ResearchReport(
        session_id=session_obj.id,
        title="Report v1",
        executive_summary="Summary",
    )
    db_session.add_all([execution, finding, report])
    db_session.flush()

    review = HumanReview(
        session_id=session_obj.id,
        report_id=report.id,
        decision=ReviewDecision.REVISION_REQUESTED.value,
    )
    db_session.add(review)
    db_session.commit()

    # 1. Deleting a child task preserves historical executions and findings (task_id becomes NULL)
    db_session.delete(task)
    db_session.commit()
    db_session.expire_all()

    kept_exec = db_session.execute(select(AgentExecution)).scalar_one()
    kept_finding = db_session.execute(select(ResearchFinding)).scalar_one()
    assert kept_exec.task_id is None
    assert kept_finding.task_id is None

    # 2. Deleting a HumanReview does NOT delete its ResearchReport
    db_session.delete(review)
    db_session.commit()
    assert db_session.execute(select(ResearchReport)).scalar_one_or_none() is not None

    # 3. Deleting the ResearchSession cascades to all remaining children
    db_session.delete(session_obj)
    db_session.commit()
    assert db_session.execute(select(AgentExecution)).scalars().all() == []
    assert db_session.execute(select(ResearchSource)).scalars().all() == []
    assert db_session.execute(select(ResearchFinding)).scalars().all() == []
    assert db_session.execute(select(ResearchReport)).scalars().all() == []
