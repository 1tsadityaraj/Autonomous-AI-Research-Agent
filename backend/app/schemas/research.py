"""Pydantic v2 API schemas separated from SQLAlchemy ORM models."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.db.base import ReviewDecision, SessionStatus, VerificationStatus


class ResearchSessionCreate(BaseModel):
    """Schema for creating a new research session."""

    title: str | None = Field(default=None, max_length=300)
    research_query: str = Field(..., min_length=10, max_length=4000)
    description: str | None = Field(default=None, max_length=4000)
    research_depth: Literal["quick", "standard", "deep"] = "standard"


class ResearchSessionResponse(BaseModel):
    """Serialized ResearchSession API response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    research_query: str
    description: str | None = None
    status: SessionStatus
    research_depth: str
    total_tasks: int
    completed_tasks: int
    created_at: datetime
    updated_at: datetime


class ResearchTaskResponse(BaseModel):
    """Serialized ResearchTask API response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    title: str
    description: str
    task_order: int
    status: str
    assigned_agent: str
    created_at: datetime
    completed_at: datetime | None = None


class ResearchSourceResponse(BaseModel):
    """Serialized ResearchSource API response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    title: str
    url: str
    domain: str
    snippet: str | None = None
    extracted_content: str | None = None
    published_date: datetime | None = None
    source_type: str
    credibility_status: str
    created_at: datetime


class VerifiedClaimResponse(BaseModel):
    """Serialized VerifiedClaim API response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    claim_text: str
    verification_status: VerificationStatus
    confidence_score: float
    supporting_sources: list[Any]
    contradicting_sources: list[Any]
    verification_notes: str
    created_at: datetime


class ResearchReportResponse(BaseModel):
    """Serialized ResearchReport API response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    title: str
    executive_summary: str
    report_content: dict[str, Any]
    pdf_path: str | None = None
    version: int
    status: str
    created_at: datetime
    updated_at: datetime


class HumanReviewResponse(BaseModel):
    """Serialized HumanReview API response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    report_id: UUID
    decision: ReviewDecision
    reviewer_comments: str | None = None
    created_at: datetime
