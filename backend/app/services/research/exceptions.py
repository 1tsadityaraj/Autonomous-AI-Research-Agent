"""Custom Tavily and web research exceptions with safe public error mapping."""

from fastapi import status
from tavily import (
    BadRequestError,
    InvalidAPIKeyError,
    MissingAPIKeyError,
    UsageLimitExceededError,
)

from app.core.exceptions import AppError


class TavilyAPIError(AppError):
    """Base exception for Tavily search and extraction errors."""

    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "tavily_api_error"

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


class TavilyAuthenticationError(TavilyAPIError):
    """Raised when TAVILY_API_KEY is missing or invalid."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "tavily_authentication_error"

    def __init__(
        self, message: str = "Tavily API authentication failed or key is missing."
    ) -> None:
        super().__init__(message, retryable=False)


class TavilyRateLimitError(TavilyAPIError):
    """Raised when Tavily API rate limit or quota is exceeded."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "tavily_rate_limit"

    def __init__(self, message: str = "Tavily API rate limit exceeded.") -> None:
        super().__init__(message, retryable=True)


class TavilyTimeoutError(TavilyAPIError):
    """Raised when a Tavily search or extraction request times out."""

    status_code = status.HTTP_504_GATEWAY_TIMEOUT
    error_code = "tavily_timeout"

    def __init__(self, message: str = "Tavily API request timed out.") -> None:
        super().__init__(message, retryable=True)


class TavilyExtractionError(TavilyAPIError):
    """Raised when webpage extraction fails or content cannot be accessed."""

    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "tavily_extraction_error"

    def __init__(self, message: str = "Unable to extract content from the target URL.") -> None:
        super().__init__(message, retryable=False)


class InvalidURLError(AppError):
    """Raised when a URL fails scheme/hostname validation."""

    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "invalid_url"

    def __init__(self, message: str = "Provided URL is not a valid HTTP/HTTPS address.") -> None:
        super().__init__(message)


def map_tavily_exception(exc: Exception) -> TavilyAPIError:
    """Map raw Tavily SDK, HTTPX, or network errors to safe internal exceptions."""
    if isinstance(exc, TavilyAPIError):
        return exc

    if isinstance(exc, (MissingAPIKeyError, InvalidAPIKeyError)):
        return TavilyAuthenticationError(
            "Tavily API authentication failed. Verify TAVILY_API_KEY configuration."
        )

    if isinstance(exc, UsageLimitExceededError):
        return TavilyRateLimitError("Tavily API usage or rate limit exceeded.")

    if isinstance(exc, BadRequestError):
        return TavilyAPIError(
            "Tavily rejected the search or extraction request.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="tavily_bad_request",
            retryable=False,
        )

    if isinstance(exc, TimeoutError):
        return TavilyTimeoutError()

    status_code = getattr(exc, "status_code", None) or getattr(
        getattr(exc, "response", None), "status_code", None
    )
    if isinstance(status_code, int):
        if status_code in (401, 403):
            return TavilyAuthenticationError()
        if status_code == 429:
            return TavilyRateLimitError()
        if status_code in (408, 504):
            return TavilyTimeoutError()
        if 400 <= status_code < 500:
            return TavilyAPIError(
                f"Tavily rejected the request (HTTP {status_code}).",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="tavily_bad_request",
                retryable=False,
            )
        if status_code >= 500:
            return TavilyAPIError(
                f"Tavily service encountered a temporary error (HTTP {status_code}).",
                retryable=True,
            )

    if isinstance(exc, (ConnectionError, OSError)):
        return TavilyAPIError(
            "Network error while communicating with Tavily API.",
            retryable=True,
        )

    return TavilyAPIError(
        "Unexpected error while communicating with Tavily API.",
        retryable=False,
    )
