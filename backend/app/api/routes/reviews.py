"""Human-in-the-Loop review queue, decision actions, and audit history API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.routes.agent import AgentWorkflowRunner, get_session_db
from app.core.logging import get_logger
from app.services.review import (
    ApproveReviewRequest,
    PendingReviewsResponse,
    RejectReviewRequest,
    ReviewActionResponse,
    ReviewDetailResponse,
    ReviewHistoryItem,
    ReviewService,
    ReviseReviewRequest,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/reviews", tags=["human-reviews"])


class ReviewHistoryResponse(BaseModel):
    """Response for `GET /api/v1/reviews/{session_id}/history`."""

    session_id: UUID
    total: int
    reviews: list[ReviewHistoryItem] = Field(default_factory=list)


@router.get(
    "/pending",
    response_model=PendingReviewsResponse,
    summary="List research sessions awaiting human review and approval",
)
def list_pending_reviews(db: Session = Depends(get_session_db)) -> PendingReviewsResponse:
    """Return all sessions in `awaiting_approval` state ordered newest-first."""
    return ReviewService.list_pending_reviews(db)


@router.get(
    "/{session_id}",
    response_model=ReviewDetailResponse,
    summary="Get full draft review context, verification metrics, and review history",
)
def get_review_detail(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> ReviewDetailResponse:
    """Return review context, latest draft report, verification metrics, and review audit trail."""
    return ReviewService.get_review_detail(db, session_id)


@router.get(
    "/{session_id}/history",
    response_model=ReviewHistoryResponse,
    summary="Retrieve human review audit history for a research session",
)
def get_review_history(
    session_id: UUID,
    db: Session = Depends(get_session_db),
) -> ReviewHistoryResponse:
    """Return HumanReview decisions ordered newest-first."""
    items = ReviewService.get_review_history(db, session_id)
    return ReviewHistoryResponse(session_id=session_id, total=len(items), reviews=items)


@router.post(
    "/{session_id}/approve",
    response_model=ReviewActionResponse,
    summary="Approve draft research report and mark session completed",
)
def approve_report(
    session_id: UUID,
    payload: ApproveReviewRequest | None = None,
    db: Session = Depends(get_session_db),
) -> ReviewActionResponse:
    """Record approval in HumanReview, mark report approved, and mark session completed."""
    comments = payload.comments if payload else None
    result = ReviewService.approve(db, session_id, comments=comments)
    logger.info(
        "Human review decision '%s' recorded for session %s (report=%s)",
        result.decision,
        session_id,
        result.report_id,
    )
    return result


@router.post(
    "/{session_id}/revise",
    response_model=ReviewActionResponse,
    summary="Request report revision with mandatory feedback",
)
async def request_report_revision(
    session_id: UUID,
    payload: ReviseReviewRequest,
    request: Request,
    db: Session = Depends(get_session_db),
) -> ReviewActionResponse:
    """Record revision request and optionally dispatch workflow re-execution."""
    response, session_obj = ReviewService.request_revision(
        db,
        session_id,
        comments=payload.comments,
    )
    logger.info(
        "Human review decision '%s' recorded for session %s (report=%s, trigger_rerun=%s)",
        response.decision,
        session_id,
        response.report_id,
        payload.trigger_rerun,
    )
    runner: AgentWorkflowRunner | None = getattr(request.app.state, "agent_runner", None)
    if payload.trigger_rerun and runner is not None:
        runner.start(session_obj, revision_feedback=payload.comments)
    return response


@router.post(
    "/{session_id}/reject",
    response_model=ReviewActionResponse,
    summary="Reject draft research report with mandatory reason",
)
def reject_report(
    session_id: UUID,
    payload: RejectReviewRequest,
    db: Session = Depends(get_session_db),
) -> ReviewActionResponse:
    """Record rejection in HumanReview, mark report rejected, and cancel the session."""
    result = ReviewService.reject(db, session_id, reason=payload.reason)
    logger.info(
        "Human review decision '%s' recorded for session %s (report=%s)",
        result.decision,
        session_id,
        result.report_id,
    )
    return result
