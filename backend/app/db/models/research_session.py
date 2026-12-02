"""ResearchSession ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SessionStatus, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.agent_execution import AgentExecution
    from app.db.models.human_review import HumanReview
    from app.db.models.research_finding import ResearchFinding
    from app.db.models.research_report import ResearchReport
    from app.db.models.research_source import ResearchSource
    from app.db.models.research_task import ResearchTask
    from app.db.models.verified_claim import VerifiedClaim

_VALID_SESSION_STATUSES = ", ".join(f"'{s.value}'" for s in SessionStatus)


class ResearchSession(UUIDPrimaryKeyMixin, Base):
    """Top-level autonomous research session."""

    __tablename__ = "research_sessions"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({_VALID_SESSION_STATUSES})",
            name="ck_research_sessions_status",
        ),
        Index("ix_research_sessions_status", "status"),
        Index("ix_research_sessions_created_at", "created_at"),
    )

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    research_query: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        default=SessionStatus.PENDING.value,
        nullable=False,
    )
    research_depth: Mapped[str] = mapped_column(String(32), default="standard", nullable=False)
    total_tasks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_tasks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    tasks: Mapped[list["ResearchTask"]] = relationship(
        "ResearchTask",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResearchTask.task_order",
    )
    agent_executions: Mapped[list["AgentExecution"]] = relationship(
        "AgentExecution",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AgentExecution.started_at",
    )
    sources: Mapped[list["ResearchSource"]] = relationship(
        "ResearchSource",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResearchSource.created_at",
    )
    findings: Mapped[list["ResearchFinding"]] = relationship(
        "ResearchFinding",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResearchFinding.created_at",
    )
    verified_claims: Mapped[list["VerifiedClaim"]] = relationship(
        "VerifiedClaim",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="VerifiedClaim.created_at",
    )
    reports: Mapped[list["ResearchReport"]] = relationship(
        "ResearchReport",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResearchReport.version",
    )
    human_reviews: Mapped[list["HumanReview"]] = relationship(
        "HumanReview",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HumanReview.created_at",
    )
