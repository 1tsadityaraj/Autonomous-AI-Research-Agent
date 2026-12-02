"""Content extraction service using Tavily Extract with size limits and access safety."""

from collections.abc import Sequence
from typing import Any, Literal

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.research.exceptions import InvalidURLError, TavilyAPIError
from app.services.research.schemas import (
    ExtractedSourceContent,
    canonicalize_url,
    extract_domain,
    validate_http_url,
)
from app.services.research.tavily_client import TavilyClientWrapper

logger = get_logger(__name__)

_UNSUPPORTED_EXTENSIONS = (
    ".zip",
    ".tar",
    ".gz",
    ".exe",
    ".dmg",
    ".iso",
    ".mp4",
    ".mp3",
    ".wav",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
)


class ContentExtractionService:
    """Extracts readable webpage content safely while tracking accessibility and limits."""

    def __init__(
        self,
        tavily_client: TavilyClientWrapper,
        settings: Settings | None = None,
    ) -> None:
        self._tavily = tavily_client
        self._settings = settings or get_settings()

    def _truncate(self, text: str) -> tuple[str, bool]:
        limit = self._settings.max_extracted_content_chars
        cleaned = text.strip()
        if len(cleaned) <= limit:
            return cleaned, False
        return cleaned[:limit] + "\n...[truncated]", True

    @staticmethod
    def _is_unsupported_url(url: str) -> bool:
        lower = url.split("?", 1)[0].lower()
        return any(lower.endswith(ext) for ext in _UNSUPPORTED_EXTENSIONS)

    async def extract_url(
        self,
        url: str,
        *,
        title: str | None = None,
        fallback_snippet: str | None = None,
        extract_depth: Literal["basic", "advanced"] = "basic",
    ) -> ExtractedSourceContent:
        """Extract readable content for a single URL, degrading safely if inaccessible."""
        validated = validate_http_url(url)
        domain = extract_domain(validated)

        if self._is_unsupported_url(validated):
            return ExtractedSourceContent(
                url=validated,
                title=title,
                domain=domain,
                extracted_content=fallback_snippet.strip() if fallback_snippet else None,
                content_source="snippet" if fallback_snippet else "none",
                is_accessible=False,
                error_reason="Unsupported binary or media content type.",
            )

        try:
            payload = await self._tavily.extract([validated], extract_depth=extract_depth)
        except TavilyAPIError as exc:
            logger.warning("Tavily extraction failed for %s: %s", domain, exc.error_code)
            return ExtractedSourceContent(
                url=validated,
                title=title,
                domain=domain,
                extracted_content=fallback_snippet.strip() if fallback_snippet else None,
                content_source="snippet" if fallback_snippet else "none",
                is_accessible=False,
                error_reason=exc.message,
            )

        results = payload.get("results") or []
        failed = payload.get("failed_results") or []

        if results:
            entry = results[0]
            raw = (entry.get("raw_content") or entry.get("content") or "").strip()
            if raw:
                bounded, truncated = self._truncate(raw)
                return ExtractedSourceContent(
                    url=validated,
                    title=(entry.get("title") or title),
                    domain=domain,
                    extracted_content=bounded,
                    content_source="extracted",
                    is_accessible=True,
                    truncated=truncated,
                )

        failure_reason = "Page returned no extractable text or is inaccessible."
        if failed:
            err = failed[0].get("error")
            if isinstance(err, str) and err.strip():
                failure_reason = err.strip()

        return ExtractedSourceContent(
            url=validated,
            title=title,
            domain=domain,
            extracted_content=fallback_snippet.strip() if fallback_snippet else None,
            content_source="snippet" if fallback_snippet else "none",
            is_accessible=False,
            error_reason=failure_reason,
        )

    async def extract_batch(
        self,
        items: Sequence[dict[str, Any]],
        *,
        already_extracted_canonical_urls: set[str] | None = None,
    ) -> list[ExtractedSourceContent]:
        """Extract content for discovered search results, skipping duplicate or already-extracted URLs."""
        seen_canonical = set(already_extracted_canonical_urls or set())
        outputs: list[ExtractedSourceContent] = []
        urls_to_fetch: list[dict[str, Any]] = []

        for item in items:
            raw_url = str(item.get("url") or "")
            try:
                validated = validate_http_url(raw_url)
                canonical = canonicalize_url(validated)
            except InvalidURLError as exc:
                outputs.append(
                    ExtractedSourceContent(
                        url=raw_url,
                        title=item.get("title"),
                        domain="",
                        is_accessible=False,
                        error_reason=exc.message,
                    )
                )
                continue

            if canonical in seen_canonical:
                continue
            seen_canonical.add(canonical)

            domain = extract_domain(validated)
            pre_raw = (item.get("raw_content") or "").strip()
            snippet = (item.get("snippet") or "").strip() or None

            if pre_raw:
                bounded, truncated = self._truncate(pre_raw)
                outputs.append(
                    ExtractedSourceContent(
                        url=validated,
                        title=item.get("title"),
                        domain=domain,
                        extracted_content=bounded,
                        content_source="extracted",
                        is_accessible=True,
                        truncated=truncated,
                    )
                )
            elif self._is_unsupported_url(validated):
                outputs.append(
                    ExtractedSourceContent(
                        url=validated,
                        title=item.get("title"),
                        domain=domain,
                        extracted_content=snippet,
                        content_source="snippet" if snippet else "none",
                        is_accessible=False,
                        error_reason="Unsupported binary or media content type.",
                    )
                )
            else:
                urls_to_fetch.append(
                    {
                        "url": validated,
                        "title": item.get("title"),
                        "domain": domain,
                        "snippet": snippet,
                    }
                )

        if not urls_to_fetch:
            return outputs

        try:
            payload = await self._tavily.extract([u["url"] for u in urls_to_fetch])
            by_url = {
                (entry.get("url") or "").strip(): entry
                for entry in (payload.get("results") or [])
            }
            failed_by_url = {
                (entry.get("url") or "").strip(): entry.get("error")
                for entry in (payload.get("failed_results") or [])
            }
            for target in urls_to_fetch:
                entry = by_url.get(target["url"])
                raw = ((entry or {}).get("raw_content") or (entry or {}).get("content") or "").strip()
                if raw:
                    bounded, truncated = self._truncate(raw)
                    outputs.append(
                        ExtractedSourceContent(
                            url=target["url"],
                            title=(entry or {}).get("title") or target["title"],
                            domain=target["domain"],
                            extracted_content=bounded,
                            content_source="extracted",
                            is_accessible=True,
                            truncated=truncated,
                        )
                    )
                else:
                    outputs.append(
                        ExtractedSourceContent(
                            url=target["url"],
                            title=target["title"],
                            domain=target["domain"],
                            extracted_content=target["snippet"],
                            content_source="snippet" if target["snippet"] else "none",
                            is_accessible=False,
                            error_reason=str(
                                failed_by_url.get(target["url"])
                                or "Page content could not be extracted."
                            ),
                        )
                    )
        except TavilyAPIError as exc:
            logger.warning("Batch Tavily extract failed: %s", exc.error_code)
            for target in urls_to_fetch:
                outputs.append(
                    ExtractedSourceContent(
                        url=target["url"],
                        title=target["title"],
                        domain=target["domain"],
                        extracted_content=target["snippet"],
                        content_source="snippet" if target["snippet"] else "none",
                        is_accessible=False,
                        error_reason=exc.message,
                    )
                )

        return outputs
