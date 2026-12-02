"""Gemini LLM service package."""

from app.services.llm.exceptions import (
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiRateLimitError,
    GeminiResponseError,
    GeminiTimeoutError,
)
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.llm_service import LLMService
from app.services.llm.prompts import (
    CLAIM_VERIFICATION_PROMPT,
    PROMPT_REGISTRY,
    REPORT_GENERATION_PROMPT,
    RESEARCH_ANALYSIS_PROMPT,
    RESEARCH_PLANNING_PROMPT,
    RESEARCH_SUMMARIZATION_PROMPT,
    TASK_DECOMPOSITION_PROMPT,
    PromptTemplate,
)
from app.services.llm.schemas import (
    ClaimVerificationSchema,
    LLMGenerationConfig,
    LLMJsonResult,
    LLMStructuredResult,
    LLMTextResult,
    LLMUsageMetadata,
    ResearchAnalysisSchema,
    ResearchPlanSchema,
    ResearchTaskSchema,
)

__all__ = [
    "CLAIM_VERIFICATION_PROMPT",
    "ClaimVerificationSchema",
    "GeminiAPIError",
    "GeminiAuthenticationError",
    "GeminiClient",
    "GeminiRateLimitError",
    "GeminiResponseError",
    "GeminiTimeoutError",
    "LLMGenerationConfig",
    "LLMJsonResult",
    "LLMService",
    "LLMStructuredResult",
    "LLMTextResult",
    "LLMUsageMetadata",
    "PROMPT_REGISTRY",
    "PromptTemplate",
    "REPORT_GENERATION_PROMPT",
    "RESEARCH_ANALYSIS_PROMPT",
    "RESEARCH_PLANNING_PROMPT",
    "RESEARCH_SUMMARIZATION_PROMPT",
    "ResearchAnalysisSchema",
    "ResearchPlanSchema",
    "ResearchTaskSchema",
    "TASK_DECOMPOSITION_PROMPT",
]
