"""Reusable asynchronous LLM Service built on GeminiClient with retry and validation."""

import asyncio
import json
import random
import re
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger
from app.services.llm.exceptions import GeminiAPIError, GeminiResponseError
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.schemas import (
    LLMGenerationConfig,
    LLMJsonResult,
    LLMStructuredResult,
    LLMTextResult,
)

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)
TResult = TypeVar("TResult")

_FENCE_PATTERN = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    match = _FENCE_PATTERN.match(cleaned)
    if match:
        return match.group(1).strip()
    return cleaned


def _extract_response_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if isinstance(text, str) and text.strip():
        return text.strip()

    candidates = getattr(response, "candidates", None) or []
    parts_text: list[str] = []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            part_text = getattr(part, "text", None)
            if isinstance(part_text, str) and part_text.strip():
                parts_text.append(part_text.strip())

    joined = "\n".join(parts_text).strip()
    if not joined:
        raise GeminiResponseError("Gemini returned an empty response.")
    return joined


class LLMService:
    """High-level async LLM interface supporting text, JSON, structured Pydantic outputs, and retries."""

    def __init__(
        self,
        client: GeminiClient,
        *,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 16.0,
    ) -> None:
        self._client = client
        self._max_retries = max_retries
        self._base_delay = base_delay
        self._max_delay = max_delay

    async def generate_with_retry(
        self,
        operation: Callable[[], Awaitable[TResult]],
        *,
        max_attempts: int | None = None,
        base_delay: float | None = None,
        max_delay: float | None = None,
    ) -> TResult:
        """Execute `operation` with bounded exponential backoff and jitter on retryable errors."""
        attempts = max_attempts or self._max_retries
        initial_delay = base_delay if base_delay is not None else self._base_delay
        cap_delay = max_delay if max_delay is not None else self._max_delay

        last_exc: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                return await operation()
            except GeminiAPIError as exc:
                last_exc = exc
                if not exc.retryable or attempt >= attempts:
                    raise
                backoff = min(cap_delay, initial_delay * (2 ** (attempt - 1)))
                jitter = random.uniform(0.0, backoff * 0.25)
                delay = round(backoff + jitter, 3)
                logger.warning(
                    "Retryable Gemini error (%s) on attempt %d/%d; retrying in %.2fs",
                    exc.error_code,
                    attempt,
                    attempts,
                    delay,
                )
                await asyncio.sleep(delay)

        if last_exc is not None:
            raise last_exc
        raise GeminiAPIError("LLM invocation failed without returning a result.")

    async def generate_text(
        self,
        prompt: str,
        *,
        config: LLMGenerationConfig | None = None,
    ) -> LLMTextResult:
        """Generate plain text from a prompt with retry and usage tracking."""
        if not prompt or not prompt.strip():
            raise GeminiResponseError("Prompt must not be empty.")

        async def _call() -> LLMTextResult:
            response, usage = await self._client.generate_content(
                prompt.strip(),
                generation_config=config,
            )
            text = _extract_response_text(response)
            return LLMTextResult(text=text, usage=usage)

        return await self.generate_with_retry(_call)

    async def generate_json(
        self,
        prompt: str,
        *,
        config: LLMGenerationConfig | None = None,
    ) -> LLMJsonResult:
        """Generate and parse JSON output from a prompt."""
        if not prompt or not prompt.strip():
            raise GeminiResponseError("Prompt must not be empty.")

        async def _call() -> LLMJsonResult:
            response, usage = await self._client.generate_content(
                prompt.strip(),
                generation_config=config,
                response_mime_type="application/json",
            )
            raw_text = _extract_response_text(response)
            cleaned = _strip_json_fences(raw_text)
            try:
                parsed = json.loads(cleaned)
            except json.JSONDecodeError as exc:
                raise GeminiResponseError(f"Gemini returned invalid JSON: {exc.msg}") from exc
            if not isinstance(parsed, (dict, list)):
                raise GeminiResponseError("Gemini JSON output must be a JSON object or array.")
            return LLMJsonResult(data=parsed, raw_text=raw_text, usage=usage)

        return await self.generate_with_retry(_call)

    async def generate_structured_output(
        self,
        prompt: str,
        schema: type[T],
        *,
        config: LLMGenerationConfig | None = None,
    ) -> LLMStructuredResult[T]:
        """Generate and validate a Pydantic v2 structured output."""
        if not prompt or not prompt.strip():
            raise GeminiResponseError("Prompt must not be empty.")

        async def _call() -> LLMStructuredResult[T]:
            response, usage = await self._client.generate_content(
                prompt.strip(),
                generation_config=config,
                response_mime_type="application/json",
                response_schema=schema,
            )

            pre_parsed = getattr(response, "parsed", None)
            if isinstance(pre_parsed, schema):
                raw_text = getattr(response, "text", None) or pre_parsed.model_dump_json()
                return LLMStructuredResult[T](parsed=pre_parsed, raw_text=raw_text, usage=usage)

            raw_text = _extract_response_text(response)
            cleaned = _strip_json_fences(raw_text)
            try:
                validated = schema.model_validate_json(cleaned)
            except (ValidationError, ValueError) as exc:
                raise GeminiResponseError(
                    f"Gemini response failed {schema.__name__} validation."
                ) from exc

            return LLMStructuredResult[T](parsed=validated, raw_text=raw_text, usage=usage)

        return await self.generate_with_retry(_call)

    async def generate_with_system_instruction(
        self,
        prompt: str,
        system_instruction: str,
        *,
        schema: type[T] | None = None,
        config: LLMGenerationConfig | None = None,
    ) -> LLMTextResult | LLMStructuredResult[T]:
        """Generate text or structured Pydantic output with an explicit system instruction."""
        merged_cfg = (config or LLMGenerationConfig()).model_copy(
            update={"system_instruction": system_instruction}
        )
        if schema is not None:
            return await self.generate_structured_output(prompt, schema, config=merged_cfg)
        return await self.generate_text(prompt, config=merged_cfg)
