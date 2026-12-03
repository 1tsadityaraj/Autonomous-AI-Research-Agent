"""Development/API endpoints and background runner for the LangGraph research workflow."""

import asyncio
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.agents.checkpointing import update_session_status
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.db.models import (
    AgentExecution,
    ResearchFinding,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    VerifiedClaim,
)
from app.db.session import get_db

logger = get_logger(__name__)
router = APIRouter(prefix="/agent", tags=["agent-workflow"])


class StartAgentResearchRequest(BaseModel):
    """Request payload for starting a LangGraph multi-agent research run."""

    research_query: str = Field(..., min_length=10, max_length=4000)
    research_depth: Literal["quick", "standard", "comprehensive", "deep"] = "standard"
    title: str | None = Field(default=None, max_length=300)


class StartAgentResearchResponse(BaseModel):
    """Response returned when an autonomous research session is queued."""

    session_id: UUID
    status: str
    research_depth: str
    message: str


class AgentResearchStatusResponse(BaseModel):
    """Live progress and artifact summary for a LangGraph research session."""

    session_id: UUID
    title: str
    research_query: str = ""
    research_depth: str = "standard"
    status: str
    current_stage: str
    completed_tasks: int
    total_tasks: int
    progress_percent: float
    sources_count: int
    findings_count: int
    verified_claims_count: int
    has_draft_report: bool
    approval_status: str
    latest_report_id: UUID | None = None
    latest_report_version: int | None = None
    latest_report_status: str | None = None
    executive_summary: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class AgentWorkflowRunner:
    """Manages asynchronous background LangGraph workflow tasks."""

    def __init__(
        self,
        *,
        settings: Settings,
        session_factory: sessionmaker[Session],
        graph: CompiledStateGraph,
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._graph = graph
        self._tasks: dict[str, asyncio.Task[None]] = {}

    def start(self, session: ResearchSession, *, revision_feedback: str | None = None) -> None:
        """Build initial ResearchState and spawn background graph execution."""
        sid = str(session.id)
        limits = self._settings.research_depth_limits(session.research_depth)
        query_text = session.research_query
        if revision_feedback:
            query_text = f"{session.research_query}\n\n[Reviewer Revision Instructions]: {revision_feedback.strip()}"
        initial_state: dict[str, Any] = {
            "session_id": sid,
            "research_query": query_text,
            "research_depth": session.research_depth,
            "research_plan": None,
            "research_questions": [],
            "research_tasks": [],
            "current_task": None,
            "search_queries": [],
            "collected_sources": [],
            "extracted_content": [],
            "research_findings": [],
            "analyzed_findings": None,
            "verified_claims": [],
            "conflicting_information": [],
            "knowledge_gaps": [],
            "research_quality_score": 0.0,
            "iteration_count": 0,
            "maximum_iterations": limits["max_iterations"],
            "maximum_tasks": limits["max_tasks"],
            "maximum_queries": limits["max_queries"],
            "current_stage": "pending",
            "execution_logs": [],
            "errors": [],
            "final_report": None,
            "approval_status": "pending",
        }
        task = asyncio.create_task(self._execute(sid, initial_state), name=f"agent-{sid}")
        self._tasks[sid] = task
        task.add_done_callback(lambda _: self._tasks.pop(sid, None))

    async def _execute(self, session_id: str, initial_state: dict[str, Any]) -> None:
        config = {"configurable": {"thread_id": session_id}}
        try:
            await self._graph.ainvoke(initial_state, config=config)
        except asyncio.CancelledError:
            logger.info("Agent workflow cancelled for session %s", session_id)
            with self._session_factory() as db:
                update_session_status(db, UUID(session_id), status="cancelled")
        except Exception as exc:
            logger.exception("Agent workflow failed for session %s", session_id, exc_info=exc)
            with self._session_factory() as db:
                update_session_status(db, UUID(session_id), status="failed")

    async def shutdown(self) -> None:
        """Cancel active workflow background tasks cleanly on app shutdown."""
        pending = [t for t in self._tasks.values() if not t.done()]
        for t in pending:
            t.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)


def get_workflow_runner(request: Request) -> AgentWorkflowRunner:
    """Resolve shared AgentWorkflowRunner from app state."""
    return request.app.state.agent_runner


def get_session_db(request: Request):
    """Yield DB session from configured session_factory (respecting test overrides)."""
    factory = getattr(request.app.state, "session_factory", None)
    if factory is None:
        yield from get_db()
        return
    db = factory()
    try:
        yield db
    finally:
        db.close()


def _ensure_allowed_environment(settings: Settings) -> None:
    if settings.app_env not in {"development", "test"}:
        raise AppError(
            "Unauthenticated agent execution is restricted outside development mode.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="forbidden_in_environment",
        )


@router.post(
    "/research",
    response_model=StartAgentResearchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start autonomous multi-agent research workflow",
)
async def start_agent_research(
    payload: StartAgentResearchRequest,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_session_db),
    runner: AgentWorkflowRunner = Depends(get_workflow_runner),
) -> StartAgentResearchResponse:
    """Create a ResearchSession and dispatch the LangGraph multi-agent workflow."""
    _ensure_allowed_environment(settings)
    raw_title = (payload.title or payload.research_query.strip().splitlines()[0])[:160]
    session_obj = ResearchSession(
        title=raw_title,
        research_query=payload.research_query.strip(),
        status="pending",
        research_depth=payload.research_depth,
        total_tasks=0,
        completed_tasks=0,
    )
    db.add(session_obj)
    db.commit()
    db.refresh(session_obj)

    logger.info(
        "Created research session %s (depth=%s)",
        session_obj.id,
        session_obj.research_depth,
    )
    runner.start(session_obj)
    return StartAgentResearchResponse(
        session_id=session_obj.id,
        status=session_obj.status,
        research_depth=session_obj.research_depth,
        message="Autonomous research workflow started.",
    )


@router.get(
    "/research/{session_id}",
    response_model=AgentResearchStatusResponse,
    summary="Get autonomous research session progress",
)
def get_agent_research_status(
    session_id: UUID,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_session_db),
) -> AgentResearchStatusResponse:
    """Return session status, current stage, task counts, and research progress."""
    _ensure_allowed_environment(settings)
    session_obj = db.execute(
        select(ResearchSession).where(ResearchSession.id == session_id)
    ).scalar_one_or_none()
    if session_obj is None:
        raise AppError(
            f"Research session {session_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="session_not_found",
        )

    sources_count = int(
        db.execute(
            select(func.count()).select_from(ResearchSource).where(ResearchSource.session_id == session_id)
        ).scalar_one()
    )
    findings_count = int(
        db.execute(
            select(func.count()).select_from(ResearchFinding).where(ResearchFinding.session_id == session_id)
        ).scalar_one()
    )
    claims_count = int(
        db.execute(
            select(func.count())
            .select_from(VerifiedClaim)
            .where(VerifiedClaim.session_id == session_id, VerifiedClaim.is_latest.is_(True))
        ).scalar_one()
    )
    reports_count = int(
        db.execute(
            select(func.count()).select_from(ResearchReport).where(ResearchReport.session_id == session_id)
        ).scalar_one()
    )
    latest_report = db.execute(
        select(ResearchReport)
        .where(ResearchReport.session_id == session_id)
        .order_by(ResearchReport.version.desc())
        .limit(1)
    ).scalar_one_or_none()
    first_exec = db.execute(
        select(AgentExecution)
        .where(AgentExecution.session_id == session_id)
        .order_by(AgentExecution.started_at.asc())
        .limit(1)
    ).scalar_one_or_none()
    latest_exec = db.execute(
        select(AgentExecution)
        .where(AgentExecution.session_id == session_id)
        .order_by(AgentExecution.started_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    total = session_obj.total_tasks
    completed = session_obj.completed_tasks
    if session_obj.status == "awaiting_approval" or session_obj.status == "completed":
        progress = 100.0
    elif total > 0:
        progress = round(min(95.0, (completed / total) * 80.0), 1)
    else:
        progress = 10.0 if session_obj.status != "pending" else 0.0

    stage = latest_exec.agent_name if latest_exec else session_obj.status
    error_msg = (
        latest_exec.error_message
        if (session_obj.status == "failed" and latest_exec and latest_exec.error_message)
        else None
    )

    if session_obj.status == "completed":
        approval = "approved"
    elif session_obj.status == "awaiting_approval":
        approval = "awaiting_approval"
    elif latest_report and latest_report.status in {"rejected", "revision_requested"}:
        approval = latest_report.status
    else:
        approval = "pending"

    completed_ts = (
        latest_exec.completed_at
        if (
            session_obj.status in {"awaiting_approval", "completed", "failed", "cancelled"}
            and latest_exec is not None
        )
        else None
    )

    return AgentResearchStatusResponse(
        session_id=session_obj.id,
        title=session_obj.title,
        research_query=session_obj.research_query,
        research_depth=session_obj.research_depth,
        status=session_obj.status,
        current_stage=stage,
        completed_tasks=completed,
        total_tasks=total,
        progress_percent=progress,
        sources_count=sources_count,
        findings_count=findings_count,
        verified_claims_count=claims_count,
        has_draft_report=reports_count > 0,
        approval_status=approval,
        latest_report_id=latest_report.id if latest_report else None,
        latest_report_version=latest_report.version if latest_report else None,
        latest_report_status=latest_report.status if latest_report else None,
        executive_summary=latest_report.executive_summary if latest_report else None,
        created_at=session_obj.created_at,
        updated_at=session_obj.updated_at,
        started_at=first_exec.started_at if first_exec else None,
        completed_at=completed_ts,
        error_message=error_msg,
    )
