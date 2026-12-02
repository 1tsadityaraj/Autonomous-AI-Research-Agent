"""Source persistence service backed by the ResearchSource SQLAlchemy model."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.research_source import ResearchSource
from app.services.research.schemas import (
    ExtractedSourceContent,
    NormalizedSearchResult,
    canonicalize_url,
)

_ACADEMIC_DOMAINS = {
    "arxiv.org",
    "nature.com",
    "science.org",
    "ieee.org",
    "acm.org",
    "springer.com",
    "sciencedirect.com",
    "pubmed.ncbi.nlm.nih.gov",
}
_DOC_DOMAINS = {"docs.python.org", "github.com", "huggingface.co", "pytorch.org", "tensorflow.org"}


def infer_source_type(domain: str) -> str:
    """Infer coarse source category from domain without asserting verification."""
    clean = domain.lower().removeprefix("www.")
    if clean in _ACADEMIC_DOMAINS or clean.endswith(".edu"):
        return "academic"
    if clean in _DOC_DOMAINS or clean.startswith("docs."):
        return "documentation"
    if clean.endswith(".gov"):
        return "government"
    return "web"


class SourceManagementService:
    """Persists, deduplicates, and updates ResearchSource rows within a session."""

    def list_session_sources(self, db: Session, session_id: UUID) -> list[ResearchSource]:
        """Return all persisted sources for `session_id`."""
        stmt = (
            select(ResearchSource)
            .where(ResearchSource.session_id == session_id)
            .order_by(ResearchSource.created_at.asc())
        )
        return list(db.execute(stmt).scalars().all())

    def existing_canonical_urls(self, db: Session, session_id: UUID) -> set[str]:
        """Return canonicalized URLs already stored for `session_id`."""
        sources = self.list_session_sources(db, session_id)
        urls: set[str] = set()
        for src in sources:
            try:
                urls.add(canonicalize_url(src.url))
            except Exception:
                urls.add(src.url)
        return urls

    def save_sources(
        self,
        db: Session,
        *,
        session_id: UUID,
        search_results: Sequence[NormalizedSearchResult],
        extracted_contents: Sequence[ExtractedSourceContent] | None = None,
    ) -> list[ResearchSource]:
        """Save or enrich unique ResearchSource records for `session_id`."""
        existing = self.list_session_sources(db, session_id)
        by_url = {src.url: src for src in existing}
        by_canonical: dict[str, ResearchSource] = {}
        for src in existing:
            try:
                by_canonical[canonicalize_url(src.url)] = src
            except Exception:
                by_canonical[src.url] = src

        extracted_by_url = {item.url: item for item in (extracted_contents or [])}
        saved: list[ResearchSource] = []

        for result in search_results:
            extracted = extracted_by_url.get(result.url)
            extracted_text = (
                extracted.extracted_content
                if extracted and extracted.content_source == "extracted"
                else result.raw_content
            )

            existing_src = by_url.get(result.url) or by_canonical.get(result.canonical_url)
            if existing_src is not None:
                if not existing_src.snippet and result.snippet:
                    existing_src.snippet = result.snippet
                if not existing_src.extracted_content and extracted_text:
                    existing_src.extracted_content = extracted_text
                if existing_src.published_date is None and result.published_date is not None:
                    existing_src.published_date = result.published_date
                saved.append(existing_src)
                continue

            new_src = ResearchSource(
                session_id=session_id,
                title=result.title[:500],
                url=result.url,
                domain=result.domain[:255],
                snippet=result.snippet,
                extracted_content=extracted_text,
                published_date=result.published_date,
                source_type=infer_source_type(result.domain),
                credibility_status="unassessed",
            )
            db.add(new_src)
            by_url[result.url] = new_src
            by_canonical[result.canonical_url] = new_src
            saved.append(new_src)

        db.commit()
        for src in saved:
            db.refresh(src)
        return saved
