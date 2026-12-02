"""Verification, source evaluation, and citation inspection API endpoints."""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.agent import get_session_db
from app.core.exceptions import AppError
from app.db.models import ResearchFinding, ResearchSession, ResearchSource, VerifiedClaim
from app.services.verification import (
    CitationEntry,
    CitationService,
    VerificationQualityMetrics,
)

router = APIRouter(prefix="/research", tags=["verification-and-citations"])


class VerificationSummaryResponse(BaseModel):
    """Response payload for `GET /api/v1/research/{session_id}/verification`."""

    session_id: UUID
    summary: VerificationQualityMetrics
    claims: list[dict[str, Any]] = Field(default_factory=list)


class SourceEvaluationItemResponse(BaseModel):
    """Source metadata & transparent evaluation indicators."""

    id: UUID
    citation_number: int | None = None
    title: str
    url: str
    domain: str
    publisher: str | None = None
    author: str | None = None
    published_date: datetime | None = None
    source_type: str
    credibility_status: str
    is_accessible: bool
    has_extracted_content: bool
    evaluation_notes: str | None = None
    evaluation_indicators: dict[str, Any] = Field(default_factory=dict)
    evaluated_at: datetime | None = None


class SessionSourcesResponse(BaseModel):
    """Response payload for `GET /api/v1/research/{session_id}/sources`."""

    session_id: UUID
    total_sources: int
    sources: list[SourceEvaluationItemResponse] = Field(default_factory=list)


class SessionCitationsResponse(BaseModel):
    """Response payload for `GET /api/v1/research/{session_id}/citations`."""

    session_id: UUID
    total_citations: int
    citations: list[CitationEntry] = Field(default_factory=list)


def _get_session_or_404(db: Session, session_id: UUID) -> ResearchSession:
    session_obj = db.execute(
        select(ResearchSession).where(ResearchSession.id == session_id)
    ).scalar_one_or_none()
    if session_obj is None:
        raise AppError(
            f"Research session {session_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="session_not_found",
        )
    return session_obj


@router.get(
    "/{session_id}/verification",
    response_model=VerificationSummaryResponse,
    summary="Retrieve claim verification results and quality metrics",
)
def get_session_verification(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> VerificationSummaryResponse:
    """Return claim-level verification results, evidence, and citation coverage metrics."""
    _get_session_or_404(db, session_id)

    claims = list(
        db.execute(
            select(VerifiedClaim)
            .where(VerifiedClaim.session_id == session_id, VerifiedClaim.is_latest.is_(True))
            .order_by(VerifiedClaim.created_at.asc())
        )
        .scalars()
        .all()
    )
    sources = list(
        db.execute(select(ResearchSource).where(ResearchSource.session_id == session_id))
        .scalars()
        .all()
    )

    total = len(claims)
    with_source = sum(
        1 for c in claims if (len(c.supporting_sources) + len(c.contradicting_sources)) > 0
    )
    coverage = round((with_source / total) * 100.0, 2) if total > 0 else 0.0

    independent_groups = {
        (src.evaluation_indicators or {}).get("independent_group_key") or src.domain
        for src in sources
        if src.is_accessible
        and not (src.evaluation_indicators or {}).get("is_duplicate_or_syndicated", False)
    }

    summary = VerificationQualityMetrics(
        total_claims_extracted=total,
        supported_claims=sum(1 for c in claims if c.verification_status == "supported"),
        partially_supported_claims=sum(
            1 for c in claims if c.verification_status == "partially_supported"
        ),
        contradicted_claims=sum(1 for c in claims if c.verification_status == "contradicted"),
        insufficient_evidence_claims=sum(
            1 for c in claims if c.verification_status == "insufficient_evidence"
        ),
        unverified_claims=sum(1 for c in claims if c.verification_status == "unverified"),
        independent_source_count=len(independent_groups),
        citation_coverage_percentage=coverage,
    )

    claim_dicts = [
        {
            "id": str(c.id),
            "finding_id": str(c.finding_id) if c.finding_id else None,
            "claim_text": c.claim_text,
            "verification_status": c.verification_status,
            "confidence_score": c.confidence_score,
            "supporting_evidence": c.supporting_sources,
            "contradicting_evidence": c.contradicting_sources,
            "independent_source_count": c.independent_source_count,
            "verification_notes": c.verification_notes,
            "evaluation_round": c.evaluation_round,
            "evaluated_at": c.evaluated_at.isoformat() if c.evaluated_at else None,
        }
        for c in claims
    ]

    return VerificationSummaryResponse(
        session_id=session_id,
        summary=summary,
        claims=claim_dicts,
    )


@router.get(
    "/{session_id}/sources",
    response_model=SessionSourcesResponse,
    summary="Retrieve collected sources with evaluation indicators",
)
def get_session_sources(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> SessionSourcesResponse:
    """Return source metadata, accessibility, extraction status, and evaluation indicators."""
    _get_session_or_404(db, session_id)
    sources = list(
        db.execute(
            select(ResearchSource)
            .where(ResearchSource.session_id == session_id)
            .order_by(ResearchSource.citation_number.asc().nulls_last(), ResearchSource.created_at.asc())
        )
        .scalars()
        .all()
    )
    items = [
        SourceEvaluationItemResponse(
            id=s.id,
            citation_number=s.citation_number,
            title=s.title,
            url=s.url,
            domain=s.domain,
            publisher=s.publisher,
            author=s.author,
            published_date=s.published_date,
            source_type=s.source_type,
            credibility_status=s.credibility_status,
            is_accessible=s.is_accessible,
            has_extracted_content=bool((s.extracted_content or "").strip()),
            evaluation_notes=s.evaluation_notes,
            evaluation_indicators=s.evaluation_indicators or {},
            evaluated_at=s.evaluated_at,
        )
        for s in sources
    ]
    return SessionSourcesResponse(
        session_id=session_id,
        total_sources=len(items),
        sources=items,
    )


@router.get(
    "/{session_id}/citations",
    response_model=SessionCitationsResponse,
    summary="Retrieve formatted citations linked to claims and findings",
)
def get_session_citations(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> SessionCitationsResponse:
    """Return traceable citations formatted cleanly with claim and finding links."""
    _get_session_or_404(db, session_id)
    sources = list(
        db.execute(
            select(ResearchSource)
            .where(ResearchSource.session_id == session_id)
            .order_by(ResearchSource.citation_number.asc().nulls_last(), ResearchSource.created_at.asc())
        )
        .scalars()
        .all()
    )
    claims = list(
        db.execute(
            select(VerifiedClaim).where(
                VerifiedClaim.session_id == session_id,
                VerifiedClaim.is_latest.is_(True),
            )
        )
        .scalars()
        .all()
    )
    findings = list(
        db.execute(select(ResearchFinding).where(ResearchFinding.session_id == session_id))
        .scalars()
        .all()
    )

    source_dicts = [
        {
            "id": str(s.id),
            "citation_number": s.citation_number,
            "title": s.title,
            "publisher": s.publisher,
            "published_date": s.published_date,
            "url": s.url,
        }
        for s in sources
    ]
    claim_dicts = [
        {
            "id": str(c.id),
            "supporting_sources": c.supporting_sources,
            "contradicting_sources": c.contradicting_sources,
        }
        for c in claims
    ]
    finding_dicts = [
        {
            "id": str(f.id),
            "supporting_source_ids": [str(f.source_id)],
        }
        for f in findings
    ]

    entries = CitationService().build_citations(
        sources=source_dicts,
        claims=claim_dicts,
        findings=finding_dicts,
        strict=False,
    )
    return SessionCitationsResponse(
        session_id=session_id,
        total_citations=len(entries),
        citations=entries,
    )
