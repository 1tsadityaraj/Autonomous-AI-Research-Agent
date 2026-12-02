"""Reusable Google Gen AI (Gemini) client wrapper with lifecycle management."""

import asyncio
import time
from datetime import UTC, datetime
from typing import Any

from google import genai
from google.genai import types

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.llm.exceptions import (
    GeminiAuthenticationError,
    GeminiTimeoutError,
    map_gemini_exception,
)
from app.services.llm.schemas import LLMGenerationConfig, LLMUsageMetadata

logger = get_logger(__name__)


class GeminiClient:
    """Manages a shared `google.genai.Client` instance and executes async content calls."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        sdk_client: genai.Client | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client: genai.Client | None = sdk_client

    @property
    def default_model(self) -> str:
        """Return configured Gemini model identifier."""
        return self._settings.gemini_model

    @property
    def is_configured(self) -> bool:
        """Return True if an API key is present or an injected client is provided."""
        return self._client is not None or bool(
            self._settings.gemini_api_key.get_secret_value().strip()
        )

    def get_client(self) -> genai.Client:
        """Lazily construct and reuse a single `google.genai.Client` instance."""
        if self._client is not None:
            return self._client

        api_key = self._settings.gemini_api_key.get_secret_value().strip()
        if not api_key:
            raise GeminiAuthenticationError(
                "GEMINI_API_KEY is not configured. Set it in backend/.env before calling Gemini."
            )

        timeout_ms = int(self._settings.gemini_timeout * 1000)
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        logger.info("Initialized Gemini SDK client (model=%s)", self._settings.gemini_model)
        return self._client

    def build_config(
        self,
        generation_config: LLMGenerationConfig | None = None,
        *,
        response_mime_type: str | None = None,
        response_schema: Any = None,
    ) -> types.GenerateContentConfig:
        """Construct a `GenerateContentConfig` merging defaults with per-call overrides."""
        cfg = generation_config or LLMGenerationConfig()
        temperature = (
            cfg.temperature if cfg.temperature is not None else self._settings.gemini_temperature
        )
        max_tokens = (
            cfg.max_output_tokens
            if cfg.max_output_tokens is not None
            else self._settings.gemini_max_output_tokens
        )

        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if cfg.system_instruction:
            config_kwargs["system_instruction"] = cfg.system_instruction
        if response_mime_type:
            config_kwargs["response_mime_type"] = response_mime_type
        if response_schema is not None:
            config_kwargs["response_schema"] = response_schema

        return types.GenerateContentConfig(**config_kwargs)

    async def generate_content(
        self,
        prompt: str,
        *,
        generation_config: LLMGenerationConfig | None = None,
        response_mime_type: str | None = None,
        response_schema: Any = None,
    ) -> tuple[Any, LLMUsageMetadata]:
        """Execute an asynchronous Gemini `generate_content` call with timeout & usage capture."""
        client = self.get_client()
        cfg = generation_config or LLMGenerationConfig()
        model_name = (cfg.model or self._settings.gemini_model).strip()
        timeout_seconds = cfg.timeout or self._settings.gemini_timeout
        sdk_config = self.build_config(
            cfg,
            response_mime_type=response_mime_type,
            response_schema=response_schema,
        )

        request_ts = datetime.now(UTC)
        started = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=sdk_config,
                ),
                timeout=timeout_seconds,
            )
        except TimeoutError as exc:
            raise GeminiTimeoutError(
                f"Gemini request exceeded {timeout_seconds:.1f}s timeout."
            ) from exc
        except Exception as exc:
            raise map_gemini_exception(exc) from exc

        duration = round(time.perf_counter() - started, 4)
        usage_meta = getattr(response, "usage_metadata", None)
        usage = LLMUsageMetadata(
            input_tokens=getattr(usage_meta, "prompt_token_count", None) if usage_meta else None,
            output_tokens=(
                getattr(usage_meta, "candidates_token_count", None) if usage_meta else None
            ),
            total_tokens=getattr(usage_meta, "total_token_count", None) if usage_meta else None,
            model_identifier=model_name,
            request_duration_seconds=duration,
            request_timestamp=request_ts,
        )
        return response, usage

    async def close(self) -> None:
        """Close underlying async and sync SDK HTTP clients cleanly."""
        if self._client is None:
            return
        try:
            aio = getattr(self._client, "aio", None)
            if aio is not None and hasattr(aio, "aclose"):
                await aio.aclose()
            if hasattr(self._client, "close"):
                self._client.close()
        finally:
            self._client = None
