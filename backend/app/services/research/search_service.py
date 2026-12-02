"""Web search, Gemini query generation, and search orchestration services."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.llm import LLMService
from app.services.research.exceptions import InvalidURLError
from app.services.research.extraction_service import ContentExtractionService
from app.services.research.schemas import (
    GeneratedSearchQueries,
    NormalizedSearchResult,
    ResearchSearchCollection,
    WebSearchResponse,
    canonicalize_url,
    extract_domain,
    validate_http_url,
)
from app.services.research.source_service import SourceManagementService, infer_source_type
from app.services.research.tavily_client import TavilyClientWrapper

logger = get_logger(__name__)

_QUERY_GEN_SYSTEM_PROMPT = (
    "You are a Research Search Strategist. Given a research objective, generate focused, "
    "high-signal web search queries across: recent technological developments, major research "
    "papers, industry applications, technical limitations, and future research directions. "
    "Keep queries concise and non-overlapping."
)


def _parse_published_date(raw_value: Any) -> datetime | None:
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None
    cleaned = raw_value.strip()
    for fmt in (
        "%Y-%m-%d",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%a, %d %b %Y %H:%M:%S %Z",
    ):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError:
        return None


class WebSearchService:
    """Executes Tavily searches and returns validated, deduplicated search results."""

    def __init__(
        self,
        tavily_client: TavilyClientWrapper,
        settings: Settings | None = None,
    ) -> None:
        self._tavily = tavily_client
        self._settings = settings or get_settings()

    async def search_web(
        self,
        query: str,
        *,
        max_results: int | None = None,
        search_depth: Literal["basic", "advanced"] | None = None,
        include_domains: Sequence[str] | None = None,
        exclude_domains: Sequence[str] | None = None,
    ) -> WebSearchResponse:
        """Search the web via Tavily, validate URLs, and deduplicate results."""
        cleaned_query = (query or "").strip()
        if len(cleaned_query) < 2:
            raise ValueError("Search query must contain at least 2 characters.")

        depth = search_depth or self._settings.tavily_search_depth
        raw_payload = await self._tavily.search(
            cleaned_query,
            max_results=max_results,
            search_depth=depth,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
        )

        normalized: list[NormalizedSearchResult] = []
        seen_canonical: set[str] = set()
        max_chars = self._settings.max_extracted_content_chars

        for entry in raw_payload.get("results") or []:
            raw_url = (entry.get("url") or "").strip()
            try:
                validated_url = validate_http_url(raw_url)
                canonical = canonicalize_url(validated_url)
            except InvalidURLError:
                logger.debug("Skipping invalid URL returned by search")
                continue

            if canonical in seen_canonical:
                continue
            seen_canonical.add(canonical)

            domain = extract_domain(validated_url)
            snippet = (entry.get("content") or "").strip() or None
            raw_content = (entry.get("raw_content") or "").strip() or None
            if raw_content and len(raw_content) > max_chars:
                raw_content = raw_content[:max_chars] + "\n...[truncated]"

            raw_score = entry.get("score")
            score = float(raw_score) if isinstance(raw_score, (int, float)) else None

            normalized.append(
                NormalizedSearchResult(
                    title=(entry.get("title") or domain or validated_url).strip(),
                    url=validated_url,
                    canonical_url=canonical,
                    domain=domain,
                    snippet=snippet,
                    raw_content=raw_content,
                    score=score,
                    published_date=_parse_published_date(entry.get("published_date")),
                    source_type=infer_source_type(domain),
                )
            )

        return WebSearchResponse(
            query=cleaned_query,
            search_depth=depth,
            results=normalized,
            total_results=len(normalized),
        )


async def generate_search_queries(
    research_objective: str,
    llm_service: LLMService,
    *,
    max_queries: int = 5,
) -> GeneratedSearchQueries:
    """Use the Gemini LLMService to generate categorized search queries for an objective."""
    prompt = (
        f"Research Objective:\n{research_objective.strip()}\n\n"
        "Generate 1 concise search query per category covering:\n"
        "1. Recent technological developments\n"
        "2. Major research papers\n"
        "3. Industry applications\n"
        "4. Technical limitations\n"
        "5. Future research directions"
    )
    result = await llm_service.generate_with_system_instruction(
        prompt,
        _QUERY_GEN_SYSTEM_PROMPT,
        schema=GeneratedSearchQueries,
    )
    assert isinstance(result.parsed, GeneratedSearchQueries)
    # Trim per-category lists gently while keeping schema structure intact
    capped = result.parsed.deduplicated_queries(max_queries=max_queries)
    logger.info("Generated %d deduplicated search queries for research objective", len(capped))
    return result.parsed


class ResearchSearchOrchestrator:
    """Coordinates query generation, web search, deduplication, extraction, and DB persistence."""

    def __init__(
        self,
        *,
        llm_service: LLMService,
        search_service: WebSearchService,
        extraction_service: ContentExtractionService,
        source_service: SourceManagementService,
    ) -> None:
        self._llm = llm_service
        self._search = search_service
        self._extractor = extraction_service
        self._sources = source_service

    async def execute(
        self,
        db: Session,
        *,
        session_id: UUID,
        research_objective: str,
        max_queries: int = 5,
        max_results_per_query: int = 5,
        search_depth: Literal["basic", "advanced"] | None = None,
    ) -> ResearchSearchCollection:
        """Run end-to-end search & extraction pipeline and persist unique sources."""
        query_plan = await generate_search_queries(
            research_objective,
            self._llm,
            max_queries=max_queries,
        )
        queries = query_plan.deduplicated_queries(max_queries=max_queries)

        existing_canonical = self._sources.existing_canonical_urls(db, session_id)
        seen_canonical: set[str] = set(existing_canonical)
        unique_results: list[NormalizedSearchResult] = []
        duplicates_removed = 0

        for query in queries:
            response = await self._search.search_web(
                query,
                max_results=max_results_per_query,
                search_depth=search_depth,
            )
            for item in response.results:
                if item.canonical_url in seen_canonical:
                    duplicates_removed += 1
                    continue
                seen_canonical.add(item.canonical_url)
                unique_results.append(item)

        extracted = await self._extractor.extract_batch(
            [item.model_dump() for item in unique_results],
            already_extracted_canonical_urls=existing_canonical,
        )
        extraction_failures = sum(1 for item in extracted if not item.is_accessible)

        persisted = self._sources.save_sources(
            db,
            session_id=session_id,
            search_results=unique_results,
            extracted_contents=extracted,
        )

        return ResearchSearchCollection(
            session_id=session_id,
            research_objective=research_objective,
            generated_queries=queries,
            search_results=unique_results,
            extracted_sources=extracted,
            saved_source_ids=[src.id for src in persisted],
            duplicates_removed=duplicates_removed,
            extraction_failures=extraction_failures,
        )

