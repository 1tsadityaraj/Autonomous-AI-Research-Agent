"""LangGraph agent extraction and DB source persistence tool wrappers."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models import ResearchSource
from app.services.research import (
    ContentExtractionService,
    ExtractedSourceContent,
    NormalizedSearchResult,
    SourceManagementService,
)


async def extract_and_persist_sources(
    db: Session,
    *,
    session_id: UUID,
    search_results: Sequence[NormalizedSearchResult],
    extraction_service: ContentExtractionService,
    source_service: SourceManagementService,
) -> tuple[list[ExtractedSourceContent], list[ResearchSource]]:
    """Extract readable webpage content for unique URLs and persist ResearchSource rows."""
    if not search_results:
        return [], []

    existing_canonical = source_service.existing_canonical_urls(db, session_id)
    extracted = await extraction_service.extract_batch(
        [item.model_dump() for item in search_results],
        already_extracted_canonical_urls=existing_canonical,
    )
    persisted = source_service.save_sources(
        db,
        session_id=session_id,
        search_results=search_results,
        extracted_contents=extracted,
    )
    return extracted, persisted
