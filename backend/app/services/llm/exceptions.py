"""Custom Gemini and LLM service exceptions with safe public error mapping."""

from fastapi import status

from app.core.exceptions import AppError


class GeminiAPIError(AppError):
    """Base exception for Gemini provider failures."""

    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "gemini_api_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        retryable: bool = False,
        details: dict | None = None,
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            error_code=error_code,
            details=details,
        )
        self.retryable = retryable


class GeminiAuthenticationError(GeminiAPIError):
    """Raised when GEMINI_API_KEY is missing, invalid, or lacks permissions."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "gemini_authentication_error"

    def __init__(self, message: str = "Gemini API authentication failed or key is missing.") -> None:
        super().__init__(message, retryable=False)


class GeminiRateLimitError(GeminiAPIError):
    """Raised when Gemini API returns HTTP 429 rate-limit / quota exhaustion."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "gemini_rate_limit"

    def __init__(self, message: str = "Gemini API rate limit exceeded.") -> None:
        super().__init__(message, retryable=True)


class GeminiTimeoutError(GeminiAPIError):
    """Raised when a Gemini generation call exceeds its configured timeout."""

    status_code = status.HTTP_504_GATEWAY_TIMEOUT
    error_code = "gemini_timeout"

    def __init__(self, message: str = "Gemini API request timed out.") -> None:
        super().__init__(message, retryable=True)


class GeminiResponseError(GeminiAPIError):
    """Raised when Gemini returns an empty, malformed, or schema-invalid response."""

    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "gemini_response_error"

    def __init__(self, message: str = "Gemini returned an invalid or empty response.") -> None:
        super().__init__(message, retryable=False)


def map_gemini_exception(exc: Exception) -> GeminiAPIError:
    """Translate raw Google Gen AI SDK or network exceptions into safe internal errors."""
    if isinstance(exc, GeminiAPIError):
        return exc

    if isinstance(exc, TimeoutError):
        return GeminiTimeoutError()

    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        if status_code in (401, 403):
            return GeminiAuthenticationError(
                "Gemini API authentication failed. Verify GEMINI_API_KEY configuration."
            )
        if status_code == 429:
            return GeminiRateLimitError()
        if status_code in (408, 504):
            return GeminiTimeoutError()
        if 400 <= status_code < 500:
            return GeminiAPIError(
                f"Gemini rejected the request (HTTP {status_code}).",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="gemini_bad_request",
                retryable=False,
            )
        if status_code >= 500:
            return GeminiAPIError(
                f"Gemini service encountered a temporary error (HTTP {status_code}).",
                retryable=True,
            )

    if isinstance(exc, (ConnectionError, OSError)):
        return GeminiAPIError(
            "Network error while communicating with Gemini API.",
            retryable=True,
        )

    return GeminiAPIError(
        "Unexpected error while communicating with Gemini API.",
        retryable=False,
    )
