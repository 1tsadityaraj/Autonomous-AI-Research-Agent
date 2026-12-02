"""Reusable Tavily SDK client wrapper with timeouts, retries, and error mapping."""

import asyncio
import random
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, Literal, TypeVar

from tavily import AsyncTavilyClient

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.research.exceptions import (
    TavilyAPIError,
    TavilyAuthenticationError,
    TavilyTimeoutError,
    map_tavily_exception,
)

logger = get_logger(__name__)
TResult = TypeVar("TResult")


class TavilyClientWrapper:
    """Manages a shared `AsyncTavilyClient` with bounded retries and safe error handling."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        sdk_client: AsyncTavilyClient | None = None,
        max_retries: int = 3,
        base_delay: float = 0.75,
        max_delay: float = 10.0,
    ) -> None:
        self._settings = settings or get_settings()
        self._client: AsyncTavilyClient | None = sdk_client
        self._max_retries = max_retries
        self._base_delay = base_delay
        self._max_delay = max_delay

    @property
    def is_configured(self) -> bool:
        """Return True when TAVILY_API_KEY is present or an SDK client is injected."""
        return self._client is not None or bool(
            self._settings.tavily_api_key.get_secret_value().strip()
        )

    def get_client(self) -> AsyncTavilyClient:
        """Lazily construct and reuse a single `AsyncTavilyClient` instance."""
        if self._client is not None:
            return self._client

        api_key = self._settings.tavily_api_key.get_secret_value().strip()
        if not api_key:
            raise TavilyAuthenticationError(
                "TAVILY_API_KEY is not configured. Set it in backend/.env before searching."
            )

        self._client = AsyncTavilyClient(api_key=api_key)
        logger.info("Initialized AsyncTavilyClient")
        return self._client

    async def _execute_with_retry(self, operation: Callable[[], Awaitable[TResult]]) -> TResult:
        last_exc: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                return await operation()
            except Exception as exc:
                mapped = map_tavily_exception(exc)
                last_exc = mapped
                if not mapped.retryable or attempt >= self._max_retries:
                    raise mapped from exc

                backoff = min(self._max_delay, self._base_delay * (2 ** (attempt - 1)))
                delay = round(backoff + random.uniform(0.0, backoff * 0.25), 3)
                logger.warning(
                    "Retryable Tavily error (%s) on attempt %d/%d; retrying in %.2fs",
                    mapped.error_code,
                    attempt,
                    self._max_retries,
                    delay,
                )
                await asyncio.sleep(delay)

        if last_exc is not None:
            raise last_exc
        raise TavilyAPIError("Tavily call failed unexpectedly.")

    async def search(
        self,
        query: str,
        *,
        max_results: int | None = None,
        search_depth: Literal["basic", "advanced"] | None = None,
        include_domains: Sequence[str] | None = None,
        exclude_domains: Sequence[str] | None = None,
        include_raw_content: bool | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Execute an asynchronous Tavily web search with timeout and retry resilience."""
        client = self.get_client()
        depth = search_depth or self._settings.tavily_search_depth
        limit = max_results or self._settings.tavily_max_results
        raw_flag = (
            self._settings.tavily_include_raw_content
            if include_raw_content is None
            else include_raw_content
        )
        timeout_sec = timeout or self._settings.tavily_timeout

        async def _call() -> dict[str, Any]:
            try:
                return await asyncio.wait_for(
                    client.search(
                        query=query,
                        search_depth=depth,
                        max_results=limit,
                        include_domains=list(include_domains) if include_domains else None,
                        exclude_domains=list(exclude_domains) if exclude_domains else None,
                        include_raw_content=raw_flag,
                        include_answer=False,
                        timeout=timeout_sec,
                    ),
                    timeout=timeout_sec,
                )
            except TimeoutError as exc:
                raise TavilyTimeoutError(
                    f"Tavily search exceeded {timeout_sec:.1f}s timeout."
                ) from exc

        return await self._execute_with_retry(_call)

    async def extract(
        self,
        urls: Sequence[str],
        *,
        extract_depth: Literal["basic", "advanced"] = "basic",
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Execute Tavily content extraction for one or more validated URLs."""
        client = self.get_client()
        timeout_sec = timeout or self._settings.tavily_timeout

        async def _call() -> dict[str, Any]:
            try:
                return await asyncio.wait_for(
                    client.extract(
                        urls=list(urls),
                        extract_depth=extract_depth,
                        timeout=timeout_sec,
                    ),
                    timeout=timeout_sec,
                )
            except TimeoutError as exc:
                raise TavilyTimeoutError(
                    f"Tavily extraction exceeded {timeout_sec:.1f}s timeout."
                ) from exc

        return await self._execute_with_retry(_call)
