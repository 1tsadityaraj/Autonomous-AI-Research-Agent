"""ResearchSource ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBType, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.research_finding import ResearchFinding
    from app.db.models.research_session import ResearchSession


class ResearchSource(UUIDPrimaryKeyMixin, Base):
    """Web source collected during research, unique per `(session_id, url)`."""

    __tablename__ = "research_sources"
    __table_args__ = (
        UniqueConstraint("session_id", "url", name="uq_research_sources_session_url"),
        Index("ix_research_sources_session_id", "session_id"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    citation_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(255), nullable=True)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    source_type: Mapped[str] = mapped_column(String(32), default="web", nullable=False)
    credibility_status: Mapped[str] = mapped_column(
        String(32), default="unassessed", nullable=False
    )
    is_accessible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    evaluation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluation_indicators: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, nullable=False
    )
    evaluated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    session: Mapped["ResearchSession"] = relationship("ResearchSession", back_populates="sources")
    findings: Mapped[list["ResearchFinding"]] = relationship(
        "ResearchFinding",
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
