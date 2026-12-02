"""Checkpointing, PostgreSQL execution tracking, and runtime dependency container."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.logging import get_logger
from app.db.base import utcnow
from app.db.models import AgentExecution, ResearchSession
from app.services.llm import LLMService
from app.services.research import (
    ContentExtractionService,
    SourceManagementService,
    WebSearchService,
)

logger = get_logger(__name__)


@dataclass(slots=True)
class AgentRuntimeContext:
    """Non-serializable service dependencies injected into compiled workflow nodes."""

    settings: Settings
    session_factory: sessionmaker[Session]
    llm_service: LLMService
    search_service: WebSearchService
    extraction_service: ContentExtractionService
    source_service: SourceManagementService


def _libpq_conninfo(sqlalchemy_url: str) -> str:
    """Convert SQLAlchemy `postgresql+psycopg://` URL into standard libpq `postgresql://` DSN."""
    if sqlalchemy_url.startswith("postgresql+psycopg://"):
        return sqlalchemy_url.replace("postgresql+psycopg://", "postgresql://", 1)
    return sqlalchemy_url


@asynccontextmanager
async def create_langgraph_checkpointer(
    settings: Settings,
    *,
    force_memory: bool = False,
) -> AsyncIterator[BaseCheckpointSaver]:
    """Provide PostgreSQL-backed `AsyncPostgresSaver`, falling back safely when DB is unavailable."""
    db_url = settings.sqlalchemy_database_url
    if force_memory or settings.app_env == "test" or not db_url.startswith("postgresql"):
        logger.info("Using in-memory LangGraph checkpointer (env=%s)", settings.app_env)
        yield MemorySaver()
        return

    conninfo = _libpq_conninfo(db_url)
    pool = AsyncConnectionPool(
        conninfo=conninfo,
        max_size=5,
        open=False,
        timeout=1.0,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
            "connect_timeout": 1,
        },
    )
    try:
        await pool.open(wait=True, timeout=1.0)
        saver = AsyncPostgresSaver(pool)
        await saver.setup()
        logger.info("Initialized PostgreSQL LangGraph checkpointer")
        yield saver
    except Exception as exc:
        logger.warning(
            "PostgreSQL checkpointer unavailable (%s); using MemorySaver fallback",
            type(exc).__name__,
        )
        await pool.close()
        yield MemorySaver()
        return

    await pool.close()


def update_session_status(
    db: Session,
    session_id: UUID,
    *,
    status: str | None = None,
    title: str | None = None,
    total_tasks: int | None = None,
    completed_tasks: int | None = None,
) -> None:
    """Persist ResearchSession progress and status updates."""
    session = db.execute(
        select(ResearchSession).where(ResearchSession.id == session_id)
    ).scalar_one_or_none()
    if session is None:
        return
    if status is not None:
        session.status = status
    if title is not None:
        session.title = title[:300]
    if total_tasks is not None:
        session.total_tasks = total_tasks
    if completed_tasks is not None:
        session.completed_tasks = completed_tasks
    session.updated_at = utcnow()
    db.commit()


def start_agent_execution(
    db: Session,
    *,
    session_id: UUID,
    agent_name: str,
    input_data: dict[str, Any],
    task_id: UUID | None = None,
) -> UUID:
    """Insert a running AgentExecution record (never storing API keys or secrets)."""
    execution = AgentExecution(
        session_id=session_id,
        task_id=task_id,
        agent_name=agent_name,
        status="running",
        input_data=input_data,
        output_data={},
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    return execution.id


def finish_agent_execution(
    db: Session,
    execution_id: UUID,
    *,
    status: str,
    output_data: dict[str, Any] | None = None,
    execution_time: float | None = None,
    tokens_used: int | None = None,
    error_message: str | None = None,
) -> None:
    """Finalize an AgentExecution record with status, duration, token usage, or safe error."""
    execution = db.execute(
        select(AgentExecution).where(AgentExecution.id == execution_id)
    ).scalar_one_or_none()
    if execution is None:
        return
    execution.status = status
    execution.output_data = output_data or {}
    execution.execution_time = execution_time
    execution.tokens_used = tokens_used
    execution.error_message = error_message
    execution.completed_at = utcnow()
    db.commit()
