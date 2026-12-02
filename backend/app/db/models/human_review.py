"""HumanReview ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, ReviewDecision, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.research_report import ResearchReport
    from app.db.models.research_session import ResearchSession

_VALID_DECISIONS = ", ".join(f"'{d.value}'" for d in ReviewDecision)


class HumanReview(UUIDPrimaryKeyMixin, Base):
    """Human approval, rejection, or revision decision for a generated report."""

    __tablename__ = "human_reviews"
    __table_args__ = (
        CheckConstraint(
            f"decision IN ({_VALID_DECISIONS})",
            name="ck_human_reviews_decision",
        ),
        Index("ix_human_reviews_session_id", "session_id"),
        Index("ix_human_reviews_report_id", "report_id"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    report_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    session: Mapped["ResearchSession"] = relationship(
        "ResearchSession", back_populates="human_reviews"
    )
    report: Mapped["ResearchReport"] = relationship(
        "ResearchReport", back_populates="human_reviews"
    )
