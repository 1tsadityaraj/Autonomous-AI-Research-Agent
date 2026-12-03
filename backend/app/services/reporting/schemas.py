"""Pydantic v2 schemas for structured PDF research reports and validation."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.services.verification.schemas import CitationEntry, VerificationQualityMetrics


class ReportFindingItem(BaseModel):
    """Finding entry with inline citation markers."""

    topic: str
    finding_text: str
    confidence_score: float = Field(default=0.5, ge=0.0, le=1.0)
    citation_numbers: list[int] = Field(default_factory=list)
    inline_citations: str = ""
    supporting_source_ids: list[str] = Field(default_factory=list)


class TopicFindingsGroup(BaseModel):
    """Topic/subtopic section grouping detailed findings and synthesis."""

    topic: str
    synthesis: str
    findings: list[ReportFindingItem] = Field(default_factory=list)


class ComparativeRow(BaseModel):
    """Comparative analysis table row."""

    dimension: str
    comparison_summary: str
    advantages_and_limitations: str = ""
    citation_numbers: list[int] = Field(default_factory=list)
    inline_citations: str = ""


class ConflictItem(BaseModel):
    """Disagreement between sources presented transparently."""

    claim_or_topic: str
    disagreement_summary: str
    supporting_citations: list[int] = Field(default_factory=list)
    contradicting_citations: list[int] = Field(default_factory=list)
    reason_for_difference: str = "Sources report differing measurements, scopes, or assumptions."


class ReportDocumentSchema(BaseModel):
    """Complete structured representation used to validate and render an academic PDF report."""

    # Cover Metadata
    session_id: UUID
    title: str = Field(..., min_length=3, max_length=300)
    subtitle: str = "Autonomous Multi-Agent Research & Verification Report"
    research_query: str
    research_depth: str = "standard"
    version: int = 1
    status: str = "draft"
    generated_at: datetime
    branding: str = "Autonomous AI Research Agent"

    # Narrative & Analytical Sections
    executive_summary: str
    key_conclusions: list[str] = Field(default_factory=list)
    methodology: dict[str, str] = Field(default_factory=dict)
    background_and_context: str = ""
    topic_groups: list[TopicFindingsGroup] = Field(default_factory=list)
    comparative_analysis: list[ComparativeRow] = Field(default_factory=list)
    conflicting_information: list[ConflictItem] = Field(default_factory=list)
    verification_metrics: VerificationQualityMetrics
    verified_claims_overview: list[dict[str, Any]] = Field(default_factory=list)
    limitations_and_gaps: list[str] = Field(default_factory=list)
    conclusion: str = ""
    references: list[CitationEntry] = Field(default_factory=list)
    source_domain_counts: dict[str, int] = Field(default_factory=dict)


class ReportMetadataResponse(BaseModel):
    """Safe API response schema for generated report metadata (no raw filesystem paths)."""

    id: UUID
    session_id: UUID
    title: str
    executive_summary: str
    version: int
    status: str
    pdf_available: bool
    created_at: datetime
    updated_at: datetime


class ReportHistoryResponse(BaseModel):
    """Paginated/list response of all report versions for a research session."""

    session_id: UUID
    total_versions: int
    reports: list[ReportMetadataResponse] = Field(default_factory=list)


class ReportListResponse(BaseModel):
    """Paginated catalog of generated reports across sessions."""

    total: int
    page: int
    page_size: int
    reports: list[ReportMetadataResponse] = Field(default_factory=list)
