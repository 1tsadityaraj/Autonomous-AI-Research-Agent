"""Read endpoints for research sessions, agent subtasks, findings, and execution logs."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.agent import get_session_db
from app.services.research.session_query_service import (
    PaginatedSessionsResponse,
    SessionExecutionsResponse,
    SessionFindingsResponse,
    SessionQueryService,
    SessionTasksResponse,
)

router = APIRouter(prefix="/research", tags=["research-sessions"])


@router.get(
    "/sessions",
    response_model=PaginatedSessionsResponse,
    summary="List, filter, search, and paginate research sessions",
)
def list_research_sessions(
    status: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    sort: str = Query(default="newest", pattern="^(newest|oldest)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_session_db),
) -> PaginatedSessionsResponse:
    """Return paginated research sessions along with global KPI summary counts."""
    return SessionQueryService.list_sessions(
        db,
        status_filter=status,
        search=search,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{session_id}/tasks",
    response_model=SessionTasksResponse,
    summary="Retrieve decomposed planner subtasks for a research session",
)
def get_session_tasks(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> SessionTasksResponse:
    """Return ordered ResearchTask items for `session_id`."""
    return SessionQueryService.get_session_tasks(db, session_id)


@router.get(
    "/{session_id}/findings",
    response_model=SessionFindingsResponse,
    summary="Retrieve synthesized research findings for a session",
)
def get_session_findings(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> SessionFindingsResponse:
    """Return persisted ResearchFinding records joined with source citation metadata."""
    return SessionQueryService.get_session_findings(db, session_id)


@router.get(
    "/{session_id}/executions",
    response_model=SessionExecutionsResponse,
    summary="Retrieve agent execution audit logs for a session",
)
def get_session_executions(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> SessionExecutionsResponse:
    """Return chronological AgentExecution records for `session_id`."""
    return SessionQueryService.get_session_executions(db, session_id)
