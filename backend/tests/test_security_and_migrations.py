"""Security controls, SSRF/path-traversal protection, rate limiting, and Alembic migration tests."""

from io import StringIO
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine

from app.core.config import Settings
from app.db import models as _db_models  # noqa: F401
from app.db.base import Base
from app.main import create_app
from app.services.reporting import LocalReportStorage, ReportValidationError
from app.services.research.exceptions import InvalidURLError
from app.services.research.schemas import validate_http_url


def test_ssrf_blocks_private_and_metadata_urls() -> None:
    """Public URLs succeed while loopback, private, link-local metadata, and internal hosts fail."""
    assert validate_http_url("https://arxiv.org/abs/2501.00001").startswith("https://arxiv.org")

    unsafe_targets = [
        "http://localhost:8000/api/v1/health",
        "http://127.0.0.1:5432/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/secret",
        "http://172.16.0.1/internal",
        "http://192.168.1.1/router",
        "http://[::1]:8000/",
        "https://service.internal/admin",
        "https://printer.local/config",
        "file:///etc/passwd",
    ]
    for bad in unsafe_targets:
        with pytest.raises(InvalidURLError):
            validate_http_url(bad)


def test_report_storage_blocks_path_traversal(tmp_path: Path) -> None:
    """Storage path resolver rejects parent traversal and outside-root file resolution."""
    cfg = Settings(app_env="test", report_storage_dir=tmp_path / "reports")
    storage = LocalReportStorage(cfg)

    with pytest.raises((ValueError, ReportValidationError, Exception)):
        storage.resolve_safe_path("../../etc/passwd")

    with pytest.raises((ValueError, ReportValidationError, Exception)):
        storage.resolve_safe_path("/etc/passwd")


def test_security_headers_and_rate_limiting_middleware(tmp_path: Path) -> None:
    """Responses carry security headers; excessive calls return HTTP 429 while /health stays exempt."""
    cfg = Settings(
        app_env="development",
        rate_limit_enabled=True,
        rate_limit_requests_per_minute=5,
        rate_limit_mutation_rpm=2,
        report_storage_dir=tmp_path / "reports",
    )
    app = create_app(cfg, force_memory_checkpointer=True)

    with TestClient(app) as client:
        # Health endpoints exempt from rate limits and include security headers
        for _ in range(6):
            h = client.get("/api/v1/health")
            assert h.status_code == 200
            assert h.headers["x-content-type-options"] == "nosniff"
            assert h.headers["x-frame-options"] == "DENY"
            assert h.headers["referrer-policy"] == "strict-origin-when-cross-origin"
            assert h.headers["cache-control"] == "no-store"
            assert "x-request-id" in h.headers

        # Non-exempt endpoint triggers 429 after exceeding rpm=5
        from uuid import uuid4

        for _ in range(5):
            res = client.get(f"/api/v1/reports/{uuid4()}")
            assert res.status_code in {404, 503}

        throttled = client.get(f"/api/v1/reports/{uuid4()}")
        assert throttled.status_code == 429
        assert "retry-after" in throttled.headers
        assert throttled.json()["error"]["code"] == "rate_limit_exceeded"


def test_production_mode_restricts_unauthenticated_and_dev_endpoints(tmp_path: Path) -> None:
    """Production configuration omits dev LLM, dev search/extract, and unauthenticated agent routes."""
    cfg = Settings(
        app_env="production",
        rate_limit_enabled=False,
        report_storage_dir=tmp_path / "reports",
    )
    app = create_app(cfg, force_memory_checkpointer=True)

    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert (
            client.post("/api/v1/llm/test", json={"prompt": "test prompt"}).status_code
            in {403, 404}
        )
        assert (
            client.post("/api/v1/research/search", json={"query": "ai news"}).status_code
            in {403, 404}
        )
        assert (
            client.post(
                "/api/v1/agent/research",
                json={"research_query": "Production unauthenticated test check"},
            ).status_code
            in {403, 404}
        )


def test_alembic_migrations_match_all_models_and_generate_clean_sql() -> None:
    """Alembic history has a single head, all ORM tables exist, and offline SQL compiles cleanly."""
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    script = ScriptDirectory.from_config(alembic_cfg)
    heads = script.get_heads()
    assert len(heads) == 1
    assert heads[0] == "0002_verification_citations"

    expected_tables = {
        "research_sessions",
        "research_tasks",
        "agent_executions",
        "research_sources",
        "research_findings",
        "verified_claims",
        "research_reports",
        "human_reviews",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    sql_buffer = StringIO()
    alembic_cfg.output_buffer = sql_buffer
    command.upgrade(alembic_cfg, "head", sql=True)
    generated_ddl = sql_buffer.getvalue()
    for table in expected_tables:
        assert table in generated_ddl
