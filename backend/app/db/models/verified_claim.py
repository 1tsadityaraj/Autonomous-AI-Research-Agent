"""VerifiedClaim ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBType, UUIDPrimaryKeyMixin, VerificationStatus, utcnow

if TYPE_CHECKING:
    from app.db.models.research_session import ResearchSession

_VALID_VERIFICATION_STATUSES = ", ".join(f"'{s.value}'" for s in VerificationStatus)


class VerifiedClaim(UUIDPrimaryKeyMixin, Base):
    """Factual claim audited against collected source evidence with historical round tracking."""

    __tablename__ = "verified_claims"
    __table_args__ = (
        CheckConstraint(
            f"verification_status IN ({_VALID_VERIFICATION_STATUSES})",
            name="ck_verified_claims_status",
        ),
        Index("ix_verified_claims_session_id", "session_id"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    finding_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_findings.id", ondelete="SET NULL"),
        nullable=True,
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32),
        default=VerificationStatus.UNVERIFIED.value,
        nullable=False,
    )
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    supporting_sources: Mapped[list[Any]] = mapped_column(JSONBType, default=list, nullable=False)
    contradicting_sources: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, nullable=False
    )
    independent_source_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    verification_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evaluation_round: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_latest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    session: Mapped["ResearchSession"] = relationship(
        "ResearchSession", back_populates="verified_claims"
    )
