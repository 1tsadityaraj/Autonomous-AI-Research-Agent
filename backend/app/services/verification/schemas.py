"""Pydantic v2 schemas for claim extraction, evidence matching, source evaluation, metrics, and citations."""

from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ClaimSchema(BaseModel):
    """Atomic factual claim extracted from research findings."""

    claim_id: str = Field(default_factory=lambda: str(uuid4()))
    claim_text: str = Field(..., min_length=8)
    finding_id: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    is_compound_split: bool = False


class ClaimExtractionLLMOutput(BaseModel):
    """Structured LLM output for atomic factual claim extraction."""

    claims: list[ClaimSchema] = Field(default_factory=list)


class EvidencePassage(BaseModel):
    """Traceable supporting, contradicting, or contextual passage from a collected source."""

    source_id: str
    url: str
    title: str
    domain: str
    stance: Literal["supporting", "contradicting", "contextual"]
    evidence_excerpt: str = Field(..., min_length=5)
    semantic_relevance: float = Field(..., ge=0.0, le=1.0)
    is_direct_evidence: bool = True


class EvidenceMatchLLMItem(BaseModel):
    """LLM match output for a single claim against candidate sources."""

    claim_id: str
    passages: list[EvidencePassage] = Field(default_factory=list)


class EvidenceMatchLLMOutput(BaseModel):
    """Batch structured output from EvidenceMatchingService."""

    matches: list[EvidenceMatchLLMItem] = Field(default_factory=list)


class EvidenceMatchResult(BaseModel):
    """Sanitized evidence matching result for a single claim."""

    claim_id: str
    claim_text: str
    supporting_passages: list[EvidencePassage] = Field(default_factory=list)
    contradicting_passages: list[EvidencePassage] = Field(default_factory=list)
    contextual_passages: list[EvidencePassage] = Field(default_factory=list)
    sources_evaluated_count: int = 0


class SourceEvaluationIndicators(BaseModel):
    """Transparent source quality & provenance indicators (never blind domain trust)."""

    is_accessible: bool
    has_publication_date: bool
    content_relevance: float = Field(..., ge=0.0, le=1.0)
    primary_vs_secondary: Literal["primary", "secondary", "unknown"]
    author: str | None = None
    publisher: str | None = None
    evidence_specificity: Literal["high", "medium", "low"]
    potential_conflict_of_interest: str | None = None
    is_duplicate_or_syndicated: bool = False
    duplicate_of_source_id: str | None = None
    independent_group_key: str


class SourceEvaluationResult(BaseModel):
    """Complete evaluation report for a collected ResearchSource."""

    source_id: str
    citation_number: int | None = None
    title: str
    url: str
    domain: str
    published_date: datetime | None = None
    source_type: str
    credibility_status: Literal["high_evidence", "moderate_evidence", "limited_evidence", "syndicated_copy", "inaccessible", "unassessed"]
    indicators: SourceEvaluationIndicators
    evaluation_notes: str
    evaluated_at: datetime


class VerifiedClaimResult(BaseModel):
    """Final verified claim assessment with traceable citations."""

    claim_id: str
    finding_id: str | None = None
    claim_text: str
    verification_status: Literal[
        "supported",
        "partially_supported",
        "contradicted",
        "insufficient_evidence",
        "unverified",
    ]
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    supporting_sources: list[dict] = Field(default_factory=list)
    contradicting_sources: list[dict] = Field(default_factory=list)
    independent_source_count: int = 0
    citation_numbers: list[int] = Field(default_factory=list)
    verification_notes: str
    evaluated_at: datetime


class VerificationQualityMetrics(BaseModel):
    """Measurable verification indicators (never collapsed into a single misleading score)."""

    total_claims_extracted: int = 0
    supported_claims: int = 0
    partially_supported_claims: int = 0
    contradicted_claims: int = 0
    insufficient_evidence_claims: int = 0
    unverified_claims: int = 0
    independent_source_count: int = 0
    citation_coverage_percentage: float = 0.0


class CitationEntry(BaseModel):
    """Formatted citation entry bound to an existing ResearchSource."""

    citation_number: int
    source_id: UUID
    title: str
    publisher: str | None = None
    published_date: datetime | None = None
    url: str
    formatted_citation: str
    linked_claim_ids: list[str] = Field(default_factory=list)
    linked_finding_ids: list[str] = Field(default_factory=list)


class VerificationWorkflowResult(BaseModel):
    """Complete verification and citation bundle returned to LangGraph and APIs."""

    claims: list[VerifiedClaimResult] = Field(default_factory=list)
    source_evaluations: list[SourceEvaluationResult] = Field(default_factory=list)
    metrics: VerificationQualityMetrics
    citations: list[CitationEntry] = Field(default_factory=list)
    research_gaps: list[str] = Field(default_factory=list)
    tokens_used: int | None = None
