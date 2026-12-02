"""ResearchReport ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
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
    from app.db.models.human_review import HumanReview
    from app.db.models.research_session import ResearchSession


class ResearchReport(UUIDPrimaryKeyMixin, Base):
    """Versioned structured research report and optional exported PDF artifact path."""

    __tablename__ = "research_reports"
    __table_args__ = (
        UniqueConstraint("session_id", "version", name="uq_research_reports_session_version"),
        Index("ix_research_reports_session_id", "session_id"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    report_content: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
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

    session: Mapped["ResearchSession"] = relationship("ResearchSession", back_populates="reports")
    human_reviews: Mapped[list["HumanReview"]] = relationship(
        "HumanReview",
        back_populates="report",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HumanReview.created_at",
    )
