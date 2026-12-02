"""Exceptions for report building, validation, PDF rendering, and storage."""

from fastapi import status

from app.core.exceptions import AppError


class ReportingError(AppError):
    """Base exception for PDF reporting failures."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "reporting_error"


class ReportValidationError(ReportingError):
    """Raised when a report fails structural, citation, or file-integrity validation."""

    status_code = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)
    error_code = "report_validation_error"


class ReportGenerationError(ReportingError):
    """Raised when ReportLab PDF compilation fails."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "report_generation_error"


class ReportNotFoundError(ReportingError):
    """Raised when a requested report or PDF file cannot be located."""

    status_code = status.HTTP_404_NOT_FOUND
    error_code = "report_not_found"
