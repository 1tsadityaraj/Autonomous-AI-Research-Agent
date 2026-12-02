"""Unit tests for GeminiClient, LLMService, structured schemas, and dev verification endpoint."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app
from app.services.llm import (
    CLAIM_VERIFICATION_PROMPT,
    RESEARCH_PLANNING_PROMPT,
    ClaimVerificationSchema,
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiClient,
    GeminiRateLimitError,
    GeminiResponseError,
    GeminiTimeoutError,
    LLMGenerationConfig,
    LLMService,
    ResearchAnalysisSchema,
    ResearchPlanSchema,
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


pytestmark = pytest.mark.anyio


def _make_response(
    *,
    text: str | None = None,
    parsed: object = None,
    prompt_tokens: int = 25,
    output_tokens: int = 40,
    total_tokens: int = 65,
) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        parsed=parsed,
        candidates=[],
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens,
            candidates_token_count=output_tokens,
            total_token_count=total_tokens,
        ),
    )


def _make_fake_sdk_client(generate_mock: AsyncMock) -> MagicMock:
    sdk_client = MagicMock()
    sdk_client.aio.models.generate_content = generate_mock
    sdk_client.aio.aclose = AsyncMock()
    sdk_client.close = MagicMock()
    return sdk_client


def test_client_initialization_and_missing_key_error() -> None:
    cfg_missing = Settings(app_env="test", gemini_api_key=SecretStr(""))
    client_missing = GeminiClient(cfg_missing)
    assert client_missing.is_configured is False
    with pytest.raises(GeminiAuthenticationError):
        client_missing.get_client()

    cfg_valid = Settings(
        app_env="test",
        gemini_api_key=SecretStr("test-gemini-key"),
        gemini_model="gemini-2.5-flash",
        gemini_timeout=45.0,
    )
    client_valid = GeminiClient(cfg_valid)
    assert client_valid.is_configured is True
    sdk_first = client_valid.get_client()
    sdk_second = client_valid.get_client()
    assert sdk_first is sdk_second
    asyncio.run(client_valid.close())


async def test_generate_text_and_usage_extraction() -> None:
    generate_mock = AsyncMock(
        return_value=_make_response(
            text="Artificial intelligence enables machines to perform tasks requiring human-like intelligence.",
            prompt_tokens=18,
            output_tokens=32,
            total_tokens=50,
        )
    )
    sdk_client = _make_fake_sdk_client(generate_mock)
    cfg = Settings(app_env="test", gemini_model="gemini-2.5-flash")
    service = LLMService(GeminiClient(cfg, sdk_client=sdk_client), base_delay=0.01)

    result = await service.generate_text("Explain AI in one sentence.")
    assert "Artificial intelligence" in result.text
    assert result.usage.input_tokens == 18
    assert result.usage.output_tokens == 32
    assert result.usage.total_tokens == 50
    assert result.usage.model_identifier == "gemini-2.5-flash"
    assert result.usage.request_duration_seconds >= 0.0


async def test_generate_structured_output_and_system_instruction() -> None:
    plan_payload = ResearchPlanSchema(
        research_title="LLM Advances 2026",
        research_objective="Compare sparse and dense LLM architectures.",
        research_questions=["How does MoE compare to dense scaling?"],
        subtopics=["Mixture of Experts", "Inference Efficiency"],
        search_queries=["MoE vs dense transformer benchmarks"],
        research_methodology="Multi-source literature synthesis and claim verification.",
    )
    generate_mock = AsyncMock(
        return_value=_make_response(
            text=plan_payload.model_dump_json(),
            parsed=None,
        )
    )
    sdk_client = _make_fake_sdk_client(generate_mock)
    cfg = Settings(app_env="test", gemini_model="gemini-2.5-flash")
    service = LLMService(GeminiClient(cfg, sdk_client=sdk_client), base_delay=0.01)

    prompt = RESEARCH_PLANNING_PROMPT.render_user_prompt(
        objective="Compare LLM architectures",
        depth="standard",
        max_subtopics=5,
    )
    result = await service.generate_with_system_instruction(
        prompt,
        RESEARCH_PLANNING_PROMPT.system_instruction,
        schema=ResearchPlanSchema,
    )
    assert isinstance(result.parsed, ResearchPlanSchema)
    assert result.parsed.research_title == "LLM Advances 2026"
    call_kwargs = generate_mock.await_args.kwargs
    assert call_kwargs["config"].system_instruction == RESEARCH_PLANNING_PROMPT.system_instruction


async def test_generate_json_handles_fences_and_rejects_invalid_json() -> None:
    fenced = '```json\n{"summary": "Ok", "items": [1, 2]}\n```'
    generate_mock = AsyncMock(return_value=_make_response(text=fenced))
    sdk_client = _make_fake_sdk_client(generate_mock)
    service = LLMService(GeminiClient(Settings(app_env="test"), sdk_client=sdk_client))

    json_result = await service.generate_json("Return JSON.")
    assert json_result.data == {"summary": "Ok", "items": [1, 2]}

    bad_mock = AsyncMock(return_value=_make_response(text="{not valid json"))
    bad_service = LLMService(
        GeminiClient(Settings(app_env="test"), sdk_client=_make_fake_sdk_client(bad_mock)),
        base_delay=0.01,
    )
    with pytest.raises(GeminiResponseError):
        await bad_service.generate_json("Return JSON.")


async def test_empty_response_raises_gemini_response_error() -> None:
    generate_mock = AsyncMock(return_value=_make_response(text="   "))
    service = LLMService(
        GeminiClient(Settings(app_env="test"), sdk_client=_make_fake_sdk_client(generate_mock)),
        base_delay=0.01,
    )
    with pytest.raises(GeminiResponseError):
        await service.generate_text("Hello")


async def test_structured_schema_validation_failure_raises_response_error() -> None:
    generate_mock = AsyncMock(return_value=_make_response(text='{"summary": "Missing required fields"}'))
    service = LLMService(
        GeminiClient(Settings(app_env="test"), sdk_client=_make_fake_sdk_client(generate_mock)),
        base_delay=0.01,
    )
    with pytest.raises(GeminiResponseError):
        await service.generate_structured_output("Analyze", ResearchAnalysisSchema)


async def test_rate_limit_retries_and_succeeds() -> None:
    class FakeRateLimitAPIError(Exception):
        code = 429

    generate_mock = AsyncMock(
        side_effect=[
            FakeRateLimitAPIError("Quota exceeded"),
            FakeRateLimitAPIError("Quota exceeded"),
            _make_response(text="Recovered response"),
        ]
    )
    service = LLMService(
        GeminiClient(Settings(app_env="test"), sdk_client=_make_fake_sdk_client(generate_mock)),
        max_retries=3,
        base_delay=0.005,
        max_delay=0.02,
    )
    result = await service.generate_text("Test retry")
    assert result.text == "Recovered response"
    assert generate_mock.await_count == 3


async def test_rate_limit_exhaustion_raises_rate_limit_error() -> None:
    class FakeRateLimitAPIError(Exception):
        code = 429

    generate_mock = AsyncMock(side_effect=FakeRateLimitAPIError("Quota exceeded"))
    service = LLMService(
        GeminiClient(Settings(app_env="test"), sdk_client=_make_fake_sdk_client(generate_mock)),
        max_retries=2,
        base_delay=0.005,
    )
    with pytest.raises(GeminiRateLimitError):
        await service.generate_text("Test exhausted")
    assert generate_mock.await_count == 2


async def test_timeout_handling_retries_and_raises_gemini_timeout_error() -> None:
    generate_mock = AsyncMock(side_effect=TimeoutError("Timed out"))
    sdk_client = _make_fake_sdk_client(generate_mock)
    cfg = Settings(app_env="test", gemini_timeout=5.0)
    service = LLMService(GeminiClient(cfg, sdk_client=sdk_client), max_retries=2, base_delay=0.005)

    with pytest.raises(GeminiTimeoutError):
        await service.generate_text(
            "Timeout check",
            config=LLMGenerationConfig(timeout=1.0),
        )
    assert generate_mock.await_count == 2


async def test_authentication_error_does_not_retry() -> None:
    class FakeAuthAPIError(Exception):
        code = 401

    generate_mock = AsyncMock(side_effect=FakeAuthAPIError("API key invalid"))
    service = LLMService(
        GeminiClient(Settings(app_env="test"), sdk_client=_make_fake_sdk_client(generate_mock)),
        max_retries=3,
        base_delay=0.005,
    )
    with pytest.raises(GeminiAuthenticationError):
        await service.generate_text("Auth check")
    assert generate_mock.await_count == 1


def test_claim_verification_guardrail_requires_supporting_evidence() -> None:
    prompt_preview = CLAIM_VERIFICATION_PROMPT.render_user_prompt(
        claim="MoE doubles throughput",
        evidence="No sources provided.",
    )
    assert "MoE doubles throughput" in prompt_preview

    claim = ClaimVerificationSchema(
        claim="Model X solves reasoning completely.",
        verification_status="supported",
        supporting_evidence=[],
        contradicting_evidence=[],
        explanation="LLM tried to mark supported without evidence.",
        confidence_score=0.95,
    )
    assert claim.verification_status == "insufficient_evidence"
    assert claim.confidence_score <= 0.35
    assert "Guardrail" in claim.explanation


def test_dev_llm_endpoint_works_in_development_and_blocked_in_production() -> None:
    generate_mock = AsyncMock(
        return_value=_make_response(text="AI simulates human cognitive processes in software.")
    )
    sdk_client = _make_fake_sdk_client(generate_mock)

    dev_settings = Settings(app_env="development", gemini_model="gemini-2.5-flash")
    dev_service = LLMService(GeminiClient(dev_settings, sdk_client=sdk_client))
    dev_app = create_app(dev_settings, llm_service_override=dev_service)

    with TestClient(dev_app) as client:
        res = client.post(
            "/api/v1/llm/test",
            json={"prompt": "Explain artificial intelligence in two sentences."},
        )
        assert res.status_code == 200
        assert res.json() == {
            "success": True,
            "response": "AI simulates human cognitive processes in software.",
            "model": "gemini-2.5-flash",
        }

        # Empty prompt rejected by Pydantic request validation
        bad_res = client.post("/api/v1/llm/test", json={"prompt": ""})
        assert bad_res.status_code == 422

    # In production mode, /api/v1/llm/test route is not registered
    prod_settings = Settings(app_env="production", gemini_model="gemini-2.5-flash")
    prod_app = create_app(prod_settings)
    with TestClient(prod_app) as prod_client:
        prod_res = prod_client.post(
            "/api/v1/llm/test",
            json={"prompt": "Hello"},
        )
        assert prod_res.status_code == 404


def test_dev_llm_endpoint_sanitizes_provider_errors() -> None:
    class FakeAuthError(Exception):
        code = 403

    generate_mock = AsyncMock(side_effect=FakeAuthError("Secret key XYZ123 rejected"))
    dev_settings = Settings(
        app_env="development",
        gemini_api_key=SecretStr("XYZ123"),
        gemini_model="gemini-2.5-flash",
    )
    dev_service = LLMService(
        GeminiClient(dev_settings, sdk_client=_make_fake_sdk_client(generate_mock)),
        max_retries=1,
    )
    dev_app = create_app(dev_settings, llm_service_override=dev_service)

    with TestClient(dev_app) as client:
        res = client.post("/api/v1/llm/test", json={"prompt": "Hello"})
        assert res.status_code == 503
        body = res.json()
        assert body["error"]["code"] == "gemini_authentication_error"
        assert "XYZ123" not in str(body)
        assert isinstance(GeminiAPIError("safe"), GeminiAPIError)
