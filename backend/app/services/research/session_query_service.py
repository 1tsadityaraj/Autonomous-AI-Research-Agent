"""Database query service for session listing, filtering, pagination, tasks, findings, and execution logs."""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.base import SessionStatus
from app.db.models import (
    AgentExecution,
    ResearchFinding,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    ResearchTask,
    VerifiedClaim,
)

ACTIVE_STATUS_VALUES = {
    SessionStatus.PENDING.value,
    SessionStatus.PLANNING.value,
    SessionStatus.RESEARCHING.value,
    SessionStatus.ANALYZING.value,
    SessionStatus.VERIFYING.value,
}


class SessionListItem(BaseModel):
    """Summary card representation of a ResearchSession with live aggregate counts."""

    session_id: UUID
    title: str
    research_query: str
    research_depth: str
    status: str
    current_stage: str
    completed_tasks: int
    total_tasks: int
    progress_percent: float
    sources_count: int
    findings_count: int
    verified_claims_count: int
    has_draft_report: bool
    latest_report_id: UUID | None = None
    latest_report_status: str | None = None
    created_at: datetime
    updated_at: datetime


class SessionSummaryCounts(BaseModel):
    """Global status breakdown across all persisted research sessions."""

    total_sessions: int = 0
    active_sessions: int = 0
    awaiting_approval_sessions: int = 0
    completed_sessions: int = 0
    failed_sessions: int = 0
    cancelled_sessions: int = 0


class PaginatedSessionsResponse(BaseModel):
    """Paginated research session directory with global KPI counts."""

    total: int
    page: int
    page_size: int
    summary: SessionSummaryCounts
    sessions: list[SessionListItem] = Field(default_factory=list)


class ResearchTaskItem(BaseModel):
    """Persisted ResearchTask row for a session."""

    id: UUID
    task_order: int
    title: str
    description: str
    status: str
    assigned_agent: str
    created_at: datetime
    completed_at: datetime | None = None


class SessionTasksResponse(BaseModel):
    """Response for `GET /api/v1/research/{session_id}/tasks`."""

    session_id: UUID
    total_tasks: int
    tasks: list[ResearchTaskItem] = Field(default_factory=list)


class ResearchFindingItem(BaseModel):
    """Persisted ResearchFinding linked with source citation metadata."""

    id: UUID
    task_id: UUID | None = None
    source_id: UUID
    source_title: str | None = None
    source_url: str | None = None
    citation_number: int | None = None
    topic: str
    finding_text: str
    relevance_score: float
    confidence_score: float
    created_at: datetime


class SessionFindingsResponse(BaseModel):
    """Response for `GET /api/v1/research/{session_id}/findings`."""

    session_id: UUID
    total_findings: int
    findings: list[ResearchFindingItem] = Field(default_factory=list)


class AgentExecutionItem(BaseModel):
    """Persisted AgentExecution audit entry without exposing secrets."""

    id: UUID
    task_id: UUID | None = None
    agent_name: str
    status: str
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    execution_time: float | None = None
    tokens_used: int | None = None
    started_at: datetime
    completed_at: datetime | None = None


class SessionExecutionsResponse(BaseModel):
    """Response for `GET /api/v1/research/{session_id}/executions`."""

    session_id: UUID
    total_executions: int
    executions: list[AgentExecutionItem] = Field(default_factory=list)


class SessionQueryService:
    """Efficient SQLAlchemy query service for session directory and execution artifacts."""

    @staticmethod
    def ensure_session_exists(db: Session, session_id: UUID) -> ResearchSession:
        session_obj = db.execute(
            select(ResearchSession).where(ResearchSession.id == session_id)
        ).scalar_one_or_none()
        if session_obj is None:
            raise AppError(
                f"Research session {session_id} not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="session_not_found",
            )
        return session_obj

    @staticmethod
    def list_sessions(
        db: Session,
        *,
        status_filter: str | None = None,
        search: str | None = None,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 12,
    ) -> PaginatedSessionsResponse:
        # Global summary counts via single grouped SQL query
        grouped_counts = db.execute(
            select(ResearchSession.status, func.count()).group_by(ResearchSession.status)
        ).all()
        counts_by_status = {str(st): int(cnt) for st, cnt in grouped_counts}
        total_all = sum(counts_by_status.values())
        summary = SessionSummaryCounts(
            total_sessions=total_all,
            active_sessions=sum(
                cnt for st, cnt in counts_by_status.items() if st in ACTIVE_STATUS_VALUES
            ),
            awaiting_approval_sessions=counts_by_status.get(
                SessionStatus.AWAITING_APPROVAL.value, 0
            ),
            completed_sessions=counts_by_status.get(SessionStatus.COMPLETED.value, 0),
            failed_sessions=counts_by_status.get(SessionStatus.FAILED.value, 0),
            cancelled_sessions=counts_by_status.get(SessionStatus.CANCELLED.value, 0),
        )

        filters = []
        if status_filter and status_filter != "all":
            valid_statuses = {s.value for s in SessionStatus}
            if status_filter not in valid_statuses:
                raise AppError(
                    f"Unsupported status filter '{status_filter}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="invalid_status_filter",
                )
            filters.append(ResearchSession.status == status_filter)

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    ResearchSession.title.ilike(pattern),
                    ResearchSession.research_query.ilike(pattern),
                )
            )

        filtered_total = int(
            db.execute(
                select(func.count()).select_from(ResearchSession).where(*filters)
            ).scalar_one()
        )

        order_clause = (
            ResearchSession.updated_at.asc()
            if sort == "oldest"
            else ResearchSession.updated_at.desc()
        )
        session_rows = list(
            db.execute(
                select(ResearchSession)
                .where(*filters)
                .order_by(order_clause, ResearchSession.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .scalars()
            .all()
        )

        if not session_rows:
            return PaginatedSessionsResponse(
                total=filtered_total,
                page=page,
                page_size=page_size,
                summary=summary,
                sessions=[],
            )

        session_ids = [s.id for s in session_rows]

        # Batched aggregate counts to avoid N+1 queries
        src_counts = {
            sid: int(cnt)
            for sid, cnt in db.execute(
                select(ResearchSource.session_id, func.count())
                .where(ResearchSource.session_id.in_(session_ids))
                .group_by(ResearchSource.session_id)
            ).all()
        }
        fnd_counts = {
            sid: int(cnt)
            for sid, cnt in db.execute(
                select(ResearchFinding.session_id, func.count())
                .where(ResearchFinding.session_id.in_(session_ids))
                .group_by(ResearchFinding.session_id)
            ).all()
        }
        clm_counts = {
            sid: int(cnt)
            for sid, cnt in db.execute(
                select(VerifiedClaim.session_id, func.count())
                .where(VerifiedClaim.session_id.in_(session_ids), VerifiedClaim.is_latest.is_(True))
                .group_by(VerifiedClaim.session_id)
            ).all()
        }

        latest_reports: dict[UUID, ResearchReport] = {}
        report_rows = list(
            db.execute(
                select(ResearchReport)
                .where(ResearchReport.session_id.in_(session_ids))
                .order_by(ResearchReport.version.desc())
            )
            .scalars()
            .all()
        )
        for rep in report_rows:
            if rep.session_id not in latest_reports:
                latest_reports[rep.session_id] = rep

        latest_agents: dict[UUID, str] = {}
        exec_rows = list(
            db.execute(
                select(AgentExecution)
                .where(AgentExecution.session_id.in_(session_ids))
                .order_by(AgentExecution.started_at.desc())
            )
            .scalars()
            .all()
        )
        for ex in exec_rows:
            if ex.session_id not in latest_agents:
                latest_agents[ex.session_id] = ex.agent_name

        items: list[SessionListItem] = []
        for s in session_rows:
            total_tasks = s.total_tasks
            completed_tasks = s.completed_tasks
            if s.status in {SessionStatus.AWAITING_APPROVAL.value, SessionStatus.COMPLETED.value}:
                progress = 100.0
            elif total_tasks > 0:
                progress = round(min(95.0, (completed_tasks / total_tasks) * 80.0), 1)
            else:
                progress = 10.0 if s.status != SessionStatus.PENDING.value else 0.0

            rep = latest_reports.get(s.id)
            items.append(
                SessionListItem(
                    session_id=s.id,
                    title=s.title,
                    research_query=s.research_query,
                    research_depth=s.research_depth,
                    status=s.status,
                    current_stage=latest_agents.get(s.id, s.status),
                    completed_tasks=completed_tasks,
                    total_tasks=total_tasks,
                    progress_percent=progress,
                    sources_count=src_counts.get(s.id, 0),
                    findings_count=fnd_counts.get(s.id, 0),
                    verified_claims_count=clm_counts.get(s.id, 0),
                    has_draft_report=rep is not None,
                    latest_report_id=rep.id if rep else None,
                    latest_report_status=rep.status if rep else None,
                    created_at=s.created_at,
                    updated_at=s.updated_at,
                )
            )

        return PaginatedSessionsResponse(
            total=filtered_total,
            page=page,
            page_size=page_size,
            summary=summary,
            sessions=items,
        )

    @classmethod
    def get_session_tasks(cls, db: Session, session_id: UUID) -> SessionTasksResponse:
        cls.ensure_session_exists(db, session_id)
        rows = list(
            db.execute(
                select(ResearchTask)
                .where(ResearchTask.session_id == session_id)
                .order_by(ResearchTask.task_order.asc(), ResearchTask.created_at.asc())
            )
            .scalars()
            .all()
        )
        return SessionTasksResponse(
            session_id=session_id,
            total_tasks=len(rows),
            tasks=[
                ResearchTaskItem(
                    id=t.id,
                    task_order=t.task_order,
                    title=t.title,
                    description=t.description,
                    status=t.status,
                    assigned_agent=t.assigned_agent,
                    created_at=t.created_at,
                    completed_at=t.completed_at,
                )
                for t in rows
            ],
        )

    @classmethod
    def get_session_findings(cls, db: Session, session_id: UUID) -> SessionFindingsResponse:
        cls.ensure_session_exists(db, session_id)
        rows = db.execute(
            select(ResearchFinding, ResearchSource)
            .join(ResearchSource, ResearchFinding.source_id == ResearchSource.id)
            .where(ResearchFinding.session_id == session_id)
            .order_by(ResearchFinding.created_at.asc())
        ).all()
        return SessionFindingsResponse(
            session_id=session_id,
            total_findings=len(rows),
            findings=[
                ResearchFindingItem(
                    id=finding.id,
                    task_id=finding.task_id,
                    source_id=finding.source_id,
                    source_title=source.title,
                    source_url=source.url,
                    citation_number=source.citation_number,
                    topic=finding.topic,
                    finding_text=finding.finding_text,
                    relevance_score=finding.relevance_score,
                    confidence_score=finding.confidence_score,
                    created_at=finding.created_at,
                )
                for finding, source in rows
            ],
        )

    @classmethod
    def get_session_executions(cls, db: Session, session_id: UUID) -> SessionExecutionsResponse:
        cls.ensure_session_exists(db, session_id)
        rows = list(
            db.execute(
                select(AgentExecution)
                .where(AgentExecution.session_id == session_id)
                .order_by(AgentExecution.started_at.asc())
            )
            .scalars()
            .all()
        )
        return SessionExecutionsResponse(
            session_id=session_id,
            total_executions=len(rows),
            executions=[
                AgentExecutionItem(
                    id=ex.id,
                    task_id=ex.task_id,
                    agent_name=ex.agent_name,
                    status=ex.status,
                    input_data=ex.input_data or {},
                    output_data=ex.output_data or {},
                    error_message=ex.error_message,
                    execution_time=ex.execution_time,
                    tokens_used=ex.tokens_used,
                    started_at=ex.started_at,
                    completed_at=ex.completed_at,
                )
                for ex in rows
            ],
        )
