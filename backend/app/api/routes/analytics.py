"""Research analytics summary API endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.agent import get_session_db
from app.services.analytics import AnalyticsService, AnalyticsSummaryResponse

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get(
    "/summary",
    response_model=AnalyticsSummaryResponse,
    summary="Retrieve aggregated workspace analytics metrics",
)
def get_analytics_summary(db: Session = Depends(get_session_db)) -> AnalyticsSummaryResponse:
    """Return session, verification, source credibility, and agent performance metrics."""
    return AnalyticsService.get_summary(db)
