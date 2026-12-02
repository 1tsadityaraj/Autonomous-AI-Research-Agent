"""Health check endpoints for application liveness and PostgreSQL readiness."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.db.session import get_db, verify_database_connection
from app.schemas.health import DatabaseHealthResponse, HealthResponse

logger = get_logger(__name__)
router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application health check",
)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Verify the FastAPI service is running."""
    return HealthResponse(
        status="healthy",
        application=settings.app_name,
    )


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    response_model_exclude_none=True,
    summary="Database connectivity check",
)
def database_health_check(db: Session = Depends(get_db)) -> DatabaseHealthResponse | JSONResponse:
    """Verify PostgreSQL connectivity via a lightweight SELECT 1 query."""
    try:
        verify_database_connection(db)
        return DatabaseHealthResponse(
            status="healthy",
            database="connected",
        )
    except Exception as exc:
        logger.warning("Database health check failed: %s", type(exc).__name__)
        payload = DatabaseHealthResponse(
            status="unhealthy",
            database="unavailable",
            detail="Database connection check failed.",
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(exclude_none=True),
        )
