"""Structured Pydantic output schemas for the Verification Agent."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class EvidenceCitation(BaseModel):
    """Traceable link between a claim and a collected source."""

    source_id: str = Field(..., min_length=1)
    url: str = Field(..., min_length=4)
    stance: Literal["supporting", "contradicting", "contextual"]
    evidence_excerpt: str = Field(..., min_length=5)


class VerifiedClaimItem(BaseModel):
    """Verification verdict for a single factual claim."""

    claim_text: str = Field(..., min_length=10)
    verification_status: Literal[
        "supported",
        "partially_supported",
        "contradicted",
        "insufficient_evidence",
        "unverified",
    ]
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    supporting_sources: list[EvidenceCitation] = Field(default_factory=list)
    contradicting_sources: list[EvidenceCitation] = Field(default_factory=list)
    verification_notes: str = Field(..., min_length=5)

    @model_validator(mode="after")
    def _enforce_evidence_grounding(self) -> "VerifiedClaimItem":
        if self.verification_status == "supported" and not self.supporting_sources:
            self.verification_status = "insufficient_evidence"
            self.confidence_score = min(self.confidence_score, 0.3)
            self.verification_notes = (
                f"{self.verification_notes} [Audit Guardrail: No supporting sources linked.]"
            ).strip()
        if self.contradicting_sources and self.verification_status == "supported":
            self.verification_status = "contradicted"
        return self


class VerificationAgentOutput(BaseModel):
    """Structured claim verification audit from the Verification Agent."""

    claims: list[VerifiedClaimItem] = Field(default_factory=list)
    overall_verification_notes: str = ""
