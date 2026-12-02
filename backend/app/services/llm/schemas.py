"""Pydantic v2 schemas for LLM generation config, usage tracking, and future agent outputs."""

from datetime import UTC, datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field, model_validator

T = TypeVar("T", bound=BaseModel)


class LLMGenerationConfig(BaseModel):
    """Per-request generation parameter overrides."""

    model: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=65536)
    timeout: float | None = Field(default=None, ge=1.0, le=600.0)
    system_instruction: str | None = None


class LLMUsageMetadata(BaseModel):
    """Actual token usage and latency metadata captured from a Gemini call."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    model_identifier: str
    request_duration_seconds: float
    request_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LLMTextResult(BaseModel):
    """Result returned by text generation methods."""

    text: str
    usage: LLMUsageMetadata


class LLMJsonResult(BaseModel):
    """Result returned by JSON generation methods."""

    data: dict[str, Any] | list[Any]
    raw_text: str
    usage: LLMUsageMetadata


class LLMStructuredResult(BaseModel, Generic[T]):
    """Result returned by structured Pydantic output generation."""

    parsed: T
    raw_text: str
    usage: LLMUsageMetadata


# --- Structured Output Schemas for Upcoming LangGraph Agents ---


class ResearchPlanSchema(BaseModel):
    """Structured research plan produced by the Research Planner Agent."""

    research_title: str = Field(..., min_length=3, max_length=300)
    research_objective: str = Field(..., min_length=10)
    research_questions: list[str] = Field(..., min_length=1)
    subtopics: list[str] = Field(..., min_length=1)
    search_queries: list[str] = Field(..., min_length=1)
    research_methodology: str = Field(..., min_length=10)


class ResearchTaskSchema(BaseModel):
    """Individual research subtask decomposed from a research plan."""

    task_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=3, max_length=300)
    description: str = Field(..., min_length=10)
    search_queries: list[str] = Field(..., min_length=1)
    priority: int = Field(default=1, ge=1, le=5)


class ResearchAnalysisSchema(BaseModel):
    """Structured synthesis produced by the Analysis Agent."""

    summary: str = Field(..., min_length=20)
    key_findings: list[str] = Field(..., min_length=1)
    major_themes: list[str] = Field(..., min_length=1)
    conflicting_information: list[str] = Field(default_factory=list)
    knowledge_gaps: list[str] = Field(default_factory=list)


class ClaimVerificationSchema(BaseModel):
    """Evidence-backed verification assessment produced by the Verification Agent."""

    claim: str = Field(..., min_length=5)
    verification_status: Literal[
        "supported",
        "partially_supported",
        "contradicted",
        "insufficient_evidence",
        "unverified",
    ]
    supporting_evidence: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)
    explanation: str = Field(..., min_length=5)
    confidence_score: float = Field(..., ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _enforce_evidence_for_supported_claims(self) -> "ClaimVerificationSchema":
        """Prevent marking a claim as supported when zero supporting evidence is supplied."""
        if self.verification_status == "supported" and not self.supporting_evidence:
            self.verification_status = "insufficient_evidence"
            self.confidence_score = min(self.confidence_score, 0.35)
            self.explanation = (
                f"{self.explanation} [Guardrail: Downgraded because no supporting evidence was supplied.]"
            ).strip()
        return self
