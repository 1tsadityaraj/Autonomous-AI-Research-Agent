"""Custom exceptions for the verification and citation engine."""

from fastapi import status

from app.core.exceptions import AppError


class VerificationError(AppError):
    """Base exception for verification pipeline failures."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "verification_error"


class ClaimExtractionError(VerificationError):
    """Raised when factual claim extraction fails."""

    error_code = "claim_extraction_error"


class CitationMappingError(VerificationError):
    """Raised when a citation references a missing or invalid source record."""

    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "invalid_citation_reference"
