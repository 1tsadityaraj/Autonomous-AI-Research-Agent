"""PDF report generation, metadata, history, and secure download API endpoints."""

import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.agent import get_session_db
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.db.models import ResearchReport, ResearchSession
from app.services.reporting import (
    LocalReportStorage,
    PDFGenerator,
    ReportBuilder,
    ReportHistoryResponse,
    ReportListResponse,
    ReportMetadataResponse,
    ReportNotFoundError,
    ReportValidator,
)

router = APIRouter(prefix="/reports", tags=["reports"])


def get_report_storage(request: Request) -> LocalReportStorage:
    """Resolve configured report storage from app state."""
    storage = getattr(request.app.state, "report_storage", None)
    if storage is None:
        return LocalReportStorage(get_settings())
    return storage


def get_pdf_generator(request: Request) -> PDFGenerator:
    """Resolve PDFGenerator from app state."""
    gen = getattr(request.app.state, "pdf_generator", None)
    if gen is None:
        return PDFGenerator(get_settings(), storage=get_report_storage(request))
    return gen


def _to_metadata_response(report: ResearchReport) -> ReportMetadataResponse:
    return ReportMetadataResponse(
        id=report.id,
        session_id=report.session_id,
        title=report.title,
        executive_summary=report.executive_summary,
        version=report.version,
        status=report.status,
        pdf_available=bool(report.pdf_path),
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


@router.get(
    "",
    response_model=ReportListResponse,
    summary="List generated reports across research sessions",
)
def list_reports(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_session_db),
) -> ReportListResponse:
    """List persisted ResearchReport records ordered newest-first."""
    filters = []
    if status_filter and status_filter != "all":
        filters.append(ResearchReport.status == status_filter)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            ResearchReport.title.ilike(pattern) | ResearchReport.executive_summary.ilike(pattern)
        )

    total = int(
        db.execute(
            select(func.count()).select_from(ResearchReport).where(*filters)
        ).scalar_one()
    )
    rows = list(
        db.execute(
            select(ResearchReport)
            .where(*filters)
            .order_by(ResearchReport.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return ReportListResponse(
        total=total,
        page=page,
        page_size=page_size,
        reports=[_to_metadata_response(r) for r in rows],
    )


@router.post(
    "/{session_id}/generate",
    response_model=ReportMetadataResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a draft PDF research report from session data",
)
async def generate_draft_report(
    session_id: UUID,
    db: Session = Depends(get_session_db),
    pdf_generator: PDFGenerator = Depends(get_pdf_generator),
) -> ReportMetadataResponse:
    """Build, validate, render, and store a new draft PDF report version."""
    builder = ReportBuilder()
    validator = ReportValidator()

    next_version = (
        int(
            db.execute(
                select(func.coalesce(func.max(ResearchReport.version), 0)).where(
                    ResearchReport.session_id == session_id
                )
            ).scalar_one()
        )
        + 1
    )

    report_doc = builder.build_from_session(
        db,
        session_id,
        version=next_version,
        status="draft",
    )
    validator.validate_report_document(report_doc)
    rel_path, _, _ = await asyncio.to_thread(pdf_generator.generate_and_store, report_doc)

    db_report = ResearchReport(
        session_id=session_id,
        title=report_doc.title,
        executive_summary=report_doc.executive_summary,
        report_content=report_doc.model_dump(mode="json"),
        pdf_path=rel_path,
        version=next_version,
        status="draft",
    )
    db.add(db_report)
    db.commit()
    db.refresh(db_report)
    return _to_metadata_response(db_report)


@router.get(
    "/{session_id}/history",
    response_model=ReportHistoryResponse,
    summary="List all report versions for a research session",
)
def get_report_history(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> ReportHistoryResponse:
    """Retrieve all generated report versions associated with `session_id`."""
    session_obj = db.execute(
        select(ResearchSession).where(ResearchSession.id == session_id)
    ).scalar_one_or_none()
    if session_obj is None:
        raise ReportNotFoundError(f"Research session {session_id} not found.")

    reports = list(
        db.execute(
            select(ResearchReport)
            .where(ResearchReport.session_id == session_id)
            .order_by(ResearchReport.version.desc())
        )
        .scalars()
        .all()
    )
    return ReportHistoryResponse(
        session_id=session_id,
        total_versions=len(reports),
        reports=[_to_metadata_response(r) for r in reports],
    )


@router.get(
    "/{report_id}",
    response_model=ReportMetadataResponse,
    summary="Retrieve report metadata and status",
)
def get_report_metadata(
    report_id: UUID,
    db: Session = Depends(get_session_db),
) -> ReportMetadataResponse:
    """Return report metadata and status without exposing filesystem paths."""
    report = db.execute(
        select(ResearchReport).where(ResearchReport.id == report_id)
    ).scalar_one_or_none()
    if report is None:
        raise ReportNotFoundError(f"Research report {report_id} not found.")
    return _to_metadata_response(report)


@router.get(
    "/{report_id}/download",
    summary="Download generated PDF report",
)
def download_report_pdf(
    report_id: UUID,
    session_id: UUID | None = Query(default=None),
    db: Session = Depends(get_session_db),
    storage: LocalReportStorage = Depends(get_report_storage),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    """Download the generated PDF using a session-aware validated path."""
    report = db.execute(
        select(ResearchReport).where(ResearchReport.id == report_id)
    ).scalar_one_or_none()
    if report is None:
        raise ReportNotFoundError(f"Research report {report_id} not found.")

    if session_id is not None and report.session_id != session_id:
        raise AppError(
            "Not authorized to download a report belonging to another session.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="forbidden_report_access",
        )

    if not report.pdf_path:
        raise ReportNotFoundError("PDF file has not been generated for this report version.")

    abs_path = storage.resolve_safe_path(report.pdf_path)
    return FileResponse(
        path=abs_path,
        media_type="application/pdf",
        filename=f"research-report-{report.session_id}-v{report.version}.pdf",
    )
