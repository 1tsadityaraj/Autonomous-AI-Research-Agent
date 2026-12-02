"""Advanced Source Verification and Citation Engine."""

from app.services.verification.citation_service import CitationService, format_citation_string
from app.services.verification.claim_extractor import ClaimExtractionService
from app.services.verification.evidence_matcher import EvidenceMatchingService
from app.services.verification.exceptions import (
    CitationMappingError,
    ClaimExtractionError,
    VerificationError,
)
from app.services.verification.schemas import (
    CitationEntry,
    ClaimSchema,
    EvidenceMatchResult,
    EvidencePassage,
    SourceEvaluationIndicators,
    SourceEvaluationResult,
    VerificationQualityMetrics,
    VerificationWorkflowResult,
    VerifiedClaimResult,
)
from app.services.verification.source_evaluator import SourceEvaluationService
from app.services.verification.verification_service import VerificationService

__all__ = [
    "CitationEntry",
    "CitationMappingError",
    "CitationService",
    "ClaimExtractionError",
    "ClaimExtractionService",
    "ClaimSchema",
    "EvidenceMatchResult",
    "EvidenceMatchingService",
    "EvidencePassage",
    "SourceEvaluationIndicators",
    "SourceEvaluationResult",
    "SourceEvaluationService",
    "VerificationError",
    "VerificationQualityMetrics",
    "VerificationService",
    "VerificationWorkflowResult",
    "VerifiedClaimResult",
    "format_citation_string",
]
