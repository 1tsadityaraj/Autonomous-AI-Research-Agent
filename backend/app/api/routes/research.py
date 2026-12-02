"""Development-only endpoints for verifying Tavily web search and content extraction."""

from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.services.research import (
    ContentExtractionService,
    ExtractedSourceContent,
    WebSearchResponse,
    WebSearchService,
)

router = APIRouter(prefix="/research", tags=["research-dev"])


class DevSearchRequest(BaseModel):
    """Request payload for `POST /api/v1/research/search`."""

    query: str = Field(..., min_length=2, max_length=500)
    max_results: int = Field(default=5, ge=1, le=20)
    search_depth: Literal["basic", "advanced"] | None = None


class DevExtractRequest(BaseModel):
    """Request payload for `POST /api/v1/research/extract`."""

    url: str = Field(..., min_length=8, max_length=2048)
    extract_depth: Literal["basic", "advanced"] = "basic"


def get_search_service(request: Request) -> WebSearchService:
    """Resolve shared WebSearchService from app state."""
    return request.app.state.search_service


def get_extraction_service(request: Request) -> ContentExtractionService:
    """Resolve shared ContentExtractionService from app state."""
    return request.app.state.extraction_service


def _ensure_development(settings: Settings) -> None:
    if settings.app_env != "development":
        raise AppError(
            "Research test endpoints are disabled outside development mode.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="forbidden_in_environment",
        )


@router.post(
    "/search",
    response_model=WebSearchResponse,
    summary="Development-only Tavily search endpoint",
)
async def dev_web_search(
    payload: DevSearchRequest,
    settings: Settings = Depends(get_settings),
    search_service: WebSearchService = Depends(get_search_service),
) -> WebSearchResponse:
    """Execute a live Tavily web search in development mode."""
    _ensure_development(settings)
    return await search_service.search_web(
        payload.query,
        max_results=payload.max_results,
        search_depth=payload.search_depth,
    )


@router.post(
    "/extract",
    response_model=ExtractedSourceContent,
    summary="Development-only Tavily extraction endpoint",
)
async def dev_extract_url(
    payload: DevExtractRequest,
    settings: Settings = Depends(get_settings),
    extraction_service: ContentExtractionService = Depends(get_extraction_service),
) -> ExtractedSourceContent:
    """Extract readable content for a validated URL in development mode."""
    _ensure_development(settings)
    return await extraction_service.extract_url(
        payload.url,
        extract_depth=payload.extract_depth,
    )
