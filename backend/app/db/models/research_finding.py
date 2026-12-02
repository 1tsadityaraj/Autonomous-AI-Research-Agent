"""ResearchFinding ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.research_session import ResearchSession
    from app.db.models.research_source import ResearchSource
    from app.db.models.research_task import ResearchTask


class ResearchFinding(UUIDPrimaryKeyMixin, Base):
    """Information synthesized from collected research sources."""

    __tablename__ = "research_findings"
    __table_args__ = (Index("ix_research_findings_session_id", "session_id"),)

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    finding_text: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    session: Mapped["ResearchSession"] = relationship("ResearchSession", back_populates="findings")
    source: Mapped["ResearchSource"] = relationship("ResearchSource", back_populates="findings")
    task: Mapped["ResearchTask | None"] = relationship("ResearchTask", back_populates="findings")
