"""AgentExecution ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBType, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.research_session import ResearchSession
    from app.db.models.research_task import ResearchTask


class AgentExecution(UUIDPrimaryKeyMixin, Base):
    """Audit and telemetry log for each specialized agent invocation."""

    __tablename__ = "agent_executions"
    __table_args__ = (
        Index("ix_agent_executions_session_id", "session_id"),
        Index("ix_agent_executions_agent_name", "agent_name"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    input_data: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    output_data: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    execution_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    session: Mapped["ResearchSession"] = relationship(
        "ResearchSession", back_populates="agent_executions"
    )
    task: Mapped["ResearchTask | None"] = relationship(
        "ResearchTask", back_populates="agent_executions"
    )
