"""Human-in-the-Loop review and report approval workflow service."""

from datetime import datetime
from uuid import UUID

from fastapi import status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.base import ReviewDecision, SessionStatus, utcnow
from app.db.models import (
    HumanReview,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    VerifiedClaim,
)
from app.services.reporting.schemas import ReportMetadataResponse
from app.services.verification.schemas import VerificationQualityMetrics


class ReviewHistoryItem(BaseModel):
    """Persisted human review decision audit entry."""

    id: UUID
    session_id: UUID
    report_id: UUID
    decision: str
    reviewer_comments: str | None = None
    created_at: datetime


class PendingReviewItem(BaseModel):
    """Summary entry for a research session awaiting human approval."""

    session_id: UUID
    title: str
    research_query: str
    research_depth: str
    status: str
    sources_count: int
    findings_count: int
    verified_claims_count: int
    latest_report: ReportMetadataResponse | None = None
    review_count: int = 0
    created_at: datetime
    updated_at: datetime


class PendingReviewsResponse(BaseModel):
    """Response for `GET /api/v1/reviews/pending`."""

    total: int
    reviews: list[PendingReviewItem] = Field(default_factory=list)


class ReviewDetailResponse(BaseModel):
    """Full review context including draft report, verification metrics, and decision audit log."""

    session_id: UUID
    title: str
    research_query: str
    research_depth: str
    session_status: str
    sources_count: int
    latest_report: ReportMetadataResponse | None = None
    verification_summary: VerificationQualityMetrics
    review_history: list[ReviewHistoryItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ReviewActionResponse(BaseModel):
    """Response returned after approving, requesting revision, or rejecting a report."""

    review_id: UUID
    session_id: UUID
    report_id: UUID
    decision: str
    session_status: str
    report_status: str
    reviewer_comments: str | None = None
    message: str
    created_at: datetime


class ApproveReviewRequest(BaseModel):
    """Optional approval remarks."""

    comments: str | None = Field(default=None, max_length=2000)


class ReviseReviewRequest(BaseModel):
    """Mandatory revision guidance from human reviewer."""

    comments: str = Field(..., min_length=5, max_length=4000)
    trigger_rerun: bool = True


class RejectReviewRequest(BaseModel):
    """Mandatory rejection justification from human reviewer."""

    reason: str = Field(..., min_length=5, max_length=4000)


class ReviewService:
    """Service layer managing Human-in-the-Loop report decisions and state transitions."""

    @staticmethod
    def _to_report_meta(report: ResearchReport | None) -> ReportMetadataResponse | None:
        if report is None:
            return None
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

    @staticmethod
    def _to_history_item(row: HumanReview) -> ReviewHistoryItem:
        return ReviewHistoryItem(
            id=row.id,
            session_id=row.session_id,
            report_id=row.report_id,
            decision=row.decision,
            reviewer_comments=row.reviewer_comments,
            created_at=row.created_at,
        )

    @staticmethod
    def _build_verification_metrics(db: Session, session_id: UUID) -> VerificationQualityMetrics:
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
        return VerificationQualityMetrics(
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

    @classmethod
    def list_pending_reviews(cls, db: Session) -> PendingReviewsResponse:
        sessions = list(
            db.execute(
                select(ResearchSession)
                .where(ResearchSession.status == SessionStatus.AWAITING_APPROVAL.value)
                .order_by(ResearchSession.updated_at.desc())
            )
            .scalars()
            .all()
        )
        if not sessions:
            return PendingReviewsResponse(total=0, reviews=[])

        sids = [s.id for s in sessions]
        src_counts = {
            sid: int(cnt)
            for sid, cnt in db.execute(
                select(ResearchSource.session_id, func.count())
                .where(ResearchSource.session_id.in_(sids))
                .group_by(ResearchSource.session_id)
            ).all()
        }
        clm_counts = {
            sid: int(cnt)
            for sid, cnt in db.execute(
                select(VerifiedClaim.session_id, func.count())
                .where(VerifiedClaim.session_id.in_(sids), VerifiedClaim.is_latest.is_(True))
                .group_by(VerifiedClaim.session_id)
            ).all()
        }
        rev_counts = {
            sid: int(cnt)
            for sid, cnt in db.execute(
                select(HumanReview.session_id, func.count())
                .where(HumanReview.session_id.in_(sids))
                .group_by(HumanReview.session_id)
            ).all()
        }

        latest_reports: dict[UUID, ResearchReport] = {}
        for rep in (
            db.execute(
                select(ResearchReport)
                .where(ResearchReport.session_id.in_(sids))
                .order_by(ResearchReport.version.desc())
            )
            .scalars()
            .all()
        ):
            if rep.session_id not in latest_reports:
                latest_reports[rep.session_id] = rep

        items = [
            PendingReviewItem(
                session_id=s.id,
                title=s.title,
                research_query=s.research_query,
                research_depth=s.research_depth,
                status=s.status,
                sources_count=src_counts.get(s.id, 0),
                findings_count=len(s.findings),
                verified_claims_count=clm_counts.get(s.id, 0),
                latest_report=cls._to_report_meta(latest_reports.get(s.id)),
                review_count=rev_counts.get(s.id, 0),
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s in sessions
        ]
        return PendingReviewsResponse(total=len(items), reviews=items)

    @classmethod
    def get_review_detail(cls, db: Session, session_id: UUID) -> ReviewDetailResponse:
        session_obj = db.execute(
            select(ResearchSession).where(ResearchSession.id == session_id)
        ).scalar_one_or_none()
        if session_obj is None:
            raise AppError(
                f"Research session {session_id} not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="session_not_found",
            )

        latest_report = db.execute(
            select(ResearchReport)
            .where(ResearchReport.session_id == session_id)
            .order_by(ResearchReport.version.desc())
            .limit(1)
        ).scalar_one_or_none()

        sources_count = int(
            db.execute(
                select(func.count())
                .select_from(ResearchSource)
                .where(ResearchSource.session_id == session_id)
            ).scalar_one()
        )
        history_rows = list(
            db.execute(
                select(HumanReview)
                .where(HumanReview.session_id == session_id)
                .order_by(HumanReview.created_at.desc())
            )
            .scalars()
            .all()
        )
        metrics = cls._build_verification_metrics(db, session_id)

        return ReviewDetailResponse(
            session_id=session_obj.id,
            title=session_obj.title,
            research_query=session_obj.research_query,
            research_depth=session_obj.research_depth,
            session_status=session_obj.status,
            sources_count=sources_count,
            latest_report=cls._to_report_meta(latest_report),
            verification_summary=metrics,
            review_history=[cls._to_history_item(r) for r in history_rows],
            created_at=session_obj.created_at,
            updated_at=session_obj.updated_at,
        )

    @classmethod
    def get_review_history(cls, db: Session, session_id: UUID) -> list[ReviewHistoryItem]:
        session_exists = db.execute(
            select(ResearchSession.id).where(ResearchSession.id == session_id)
        ).scalar_one_or_none()
        if session_exists is None:
            raise AppError(
                f"Research session {session_id} not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="session_not_found",
            )
        rows = list(
            db.execute(
                select(HumanReview)
                .where(HumanReview.session_id == session_id)
                .order_by(HumanReview.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [cls._to_history_item(r) for r in rows]

    @classmethod
    def _validate_reviewable_state(
        cls,
        db: Session,
        session_id: UUID,
    ) -> tuple[ResearchSession, ResearchReport]:
        session_obj = db.execute(
            select(ResearchSession).where(ResearchSession.id == session_id)
        ).scalar_one_or_none()
        if session_obj is None:
            raise AppError(
                f"Research session {session_id} not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="session_not_found",
            )

        if session_obj.status != SessionStatus.AWAITING_APPROVAL.value:
            raise AppError(
                f"Review action rejected: session is currently '{session_obj.status}', expected 'awaiting_approval'.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="invalid_review_state_transition",
            )

        latest_report = db.execute(
            select(ResearchReport)
            .where(ResearchReport.session_id == session_id)
            .order_by(ResearchReport.version.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest_report is None:
            raise AppError(
                f"No draft report exists for session {session_id} to review.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="missing_draft_report",
            )
        return session_obj, latest_report

    @classmethod
    def approve(
        cls,
        db: Session,
        session_id: UUID,
        *,
        comments: str | None = None,
    ) -> ReviewActionResponse:
        session_obj, report_obj = cls._validate_reviewable_state(db, session_id)
        cleaned_comment = comments.strip() if comments and comments.strip() else None

        review_row = HumanReview(
            session_id=session_obj.id,
            report_id=report_obj.id,
            decision=ReviewDecision.APPROVED.value,
            reviewer_comments=cleaned_comment,
        )
        report_obj.status = ReviewDecision.APPROVED.value
        report_obj.updated_at = utcnow()
        session_obj.status = SessionStatus.COMPLETED.value
        session_obj.updated_at = utcnow()

        db.add(review_row)
        db.commit()
        db.refresh(review_row)

        return ReviewActionResponse(
            review_id=review_row.id,
            session_id=session_obj.id,
            report_id=report_obj.id,
            decision=review_row.decision,
            session_status=session_obj.status,
            report_status=report_obj.status,
            reviewer_comments=review_row.reviewer_comments,
            message="Research report approved and session marked completed.",
            created_at=review_row.created_at,
        )

    @classmethod
    def request_revision(
        cls,
        db: Session,
        session_id: UUID,
        *,
        comments: str,
    ) -> tuple[ReviewActionResponse, ResearchSession]:
        session_obj, report_obj = cls._validate_reviewable_state(db, session_id)
        cleaned = comments.strip()
        if len(cleaned) < 5:
            raise AppError(
                "Revision comments must be at least 5 characters.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="invalid_revision_comments",
            )

        review_row = HumanReview(
            session_id=session_obj.id,
            report_id=report_obj.id,
            decision=ReviewDecision.REVISION_REQUESTED.value,
            reviewer_comments=cleaned,
        )
        report_obj.status = ReviewDecision.REVISION_REQUESTED.value
        report_obj.updated_at = utcnow()
        session_obj.status = SessionStatus.PLANNING.value
        session_obj.updated_at = utcnow()

        db.add(review_row)
        db.commit()
        db.refresh(review_row)
        db.refresh(session_obj)

        response = ReviewActionResponse(
            review_id=review_row.id,
            session_id=session_obj.id,
            report_id=report_obj.id,
            decision=review_row.decision,
            session_status=session_obj.status,
            report_status=report_obj.status,
            reviewer_comments=review_row.reviewer_comments,
            message="Revision requested; workflow re-queued for refinement.",
            created_at=review_row.created_at,
        )
        return response, session_obj

    @classmethod
    def reject(
        cls,
        db: Session,
        session_id: UUID,
        *,
        reason: str,
    ) -> ReviewActionResponse:
        session_obj, report_obj = cls._validate_reviewable_state(db, session_id)
        cleaned = reason.strip()
        if len(cleaned) < 5:
            raise AppError(
                "Rejection reason must be at least 5 characters.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="invalid_rejection_reason",
            )

        review_row = HumanReview(
            session_id=session_obj.id,
            report_id=report_obj.id,
            decision=ReviewDecision.REJECTED.value,
            reviewer_comments=cleaned,
        )
        report_obj.status = ReviewDecision.REJECTED.value
        report_obj.updated_at = utcnow()
        session_obj.status = SessionStatus.CANCELLED.value
        session_obj.updated_at = utcnow()

        db.add(review_row)
        db.commit()
        db.refresh(review_row)

        return ReviewActionResponse(
            review_id=review_row.id,
            session_id=session_obj.id,
            report_id=report_obj.id,
            decision=review_row.decision,
            session_status=session_obj.status,
            report_status=report_obj.status,
            reviewer_comments=review_row.reviewer_comments,
            message="Research report rejected and session cancelled.",
            created_at=review_row.created_at,
        )
