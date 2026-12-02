"""Development-only endpoint for verifying Gemini LLM connectivity."""

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.services.llm import LLMService

router = APIRouter(prefix="/llm", tags=["llm-dev"])


class LLMTestRequest(BaseModel):
    """Validated request body for development LLM connectivity testing."""

    prompt: str = Field(..., min_length=1, max_length=2000)


class LLMTestResponse(BaseModel):
    """Sanitized response returned by `POST /api/v1/llm/test`."""

    success: bool
    response: str
    model: str


def get_llm_service(request: Request) -> LLMService:
    """Resolve shared LLMService from FastAPI app state."""
    return request.app.state.llm_service


@router.post(
    "/test",
    response_model=LLMTestResponse,
    summary="Development-only Gemini verification endpoint",
)
async def test_llm_generation(
    payload: LLMTestRequest,
    settings: Settings = Depends(get_settings),
    llm_service: LLMService = Depends(get_llm_service),
) -> LLMTestResponse:
    """Execute a short prompt against Gemini in development mode only."""
    if settings.app_env != "development":
        raise AppError(
            "The LLM test endpoint is disabled outside development mode.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="forbidden_in_environment",
        )

    result = await llm_service.generate_text(payload.prompt)
    return LLMTestResponse(
        success=True,
        response=result.text,
        model=result.usage.model_identifier,
    )
