"""SQLAlchemy DeclarativeBase, shared types, status enums, and mixins."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JSONBType = JSONB().with_variant(JSON(), "sqlite")


def utcnow() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class SessionStatus(StrEnum):
    """Lifecycle states of a ResearchSession."""

    PENDING = "pending"
    PLANNING = "planning"
    RESEARCHING = "researching"
    ANALYZING = "analyzing"
    VERIFYING = "verifying"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class VerificationStatus(StrEnum):
    """Evidence-backed verification states of a VerifiedClaim."""

    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    CONTRADICTED = "contradicted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    UNVERIFIED = "unverified"


class ReviewDecision(StrEnum):
    """Human reviewer decision options."""

    APPROVED = "approved"
    REJECTED = "rejected"
    REVISION_REQUESTED = "revision_requested"


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy 2.0 ORM models."""

    type_annotation_map = {
        dict[str, Any]: JSONBType,
        list[Any]: JSONBType,
    }


class UUIDPrimaryKeyMixin:
    """Reusable UUID primary key column mixin."""

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
