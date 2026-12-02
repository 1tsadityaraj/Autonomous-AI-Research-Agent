"""Tests for FastAPI startup, health checks, database health, CORS, and error handling."""

from collections.abc import Generator
from unittest.mock import MagicMock

from fastapi import APIRouter
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.logging import _redact_text
from app.db.session import get_db
from app.main import app, create_app


def _override_healthy_db() -> Generator[MagicMock, None, None]:
    db = MagicMock()
    db.execute.return_value = 1
    yield db


def _override_failing_db() -> Generator[MagicMock, None, None]:
    db = MagicMock()
    db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("Connection refused"))
    yield db


def test_app_startup_and_docs_metadata() -> None:
    with TestClient(app) as client:
        docs_res = client.get("/docs")
        openapi_res = client.get("/openapi.json")
        assert docs_res.status_code == 200
        assert openapi_res.status_code == 200
        schema = openapi_res.json()
        assert schema["info"]["title"] == "Autonomous AI Research Agent"
        assert schema["info"]["version"] == "0.1.0"


def test_health_endpoint_returns_expected_structure() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json() == {
            "status": "healthy",
            "application": "Autonomous AI Research Agent",
        }


def test_database_health_endpoint_healthy() -> None:
    test_app = create_app(Settings(app_env="test"))
    test_app.dependency_overrides[get_db] = _override_healthy_db
    with TestClient(test_app) as client:
        response = client.get("/api/v1/health/db")
        assert response.status_code == 200
        assert response.json() == {
            "status": "healthy",
            "database": "connected",
        }


def test_database_health_endpoint_unavailable_returns_503() -> None:
    test_app = create_app(Settings(app_env="test"))
    test_app.dependency_overrides[get_db] = _override_failing_db
    with TestClient(test_app) as client:
        response = client.get("/api/v1/health/db")
        assert response.status_code == 503
        assert response.json() == {
            "status": "unhealthy",
            "database": "unavailable",
            "detail": "Database connection check failed.",
        }


def test_cors_allows_frontend_dev_origin() -> None:
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_global_exception_handlers_return_structured_errors() -> None:
    test_app = create_app(Settings(app_env="test"))
    probe_router = APIRouter()

    @probe_router.get("/boom-app")
    def trigger_app_error() -> None:
        raise AppError("Custom domain failure", status_code=400, error_code="bad_request")

    @probe_router.get("/boom-unexpected")
    def trigger_unexpected_error() -> None:
        raise RuntimeError("Unhandled failure")

    test_app.include_router(probe_router, prefix="/api/v1")

    with TestClient(test_app, raise_server_exceptions=False) as client:
        res_app = client.get("/api/v1/boom-app")
        assert res_app.status_code == 400
        assert res_app.json() == {
            "error": {
                "code": "bad_request",
                "message": "Custom domain failure",
                "details": {},
            }
        }

        res_unexpected = client.get("/api/v1/boom-unexpected")
        assert res_unexpected.status_code == 500
        assert res_unexpected.json() == {
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected internal server error occurred.",
                "details": {},
            }
        }

        res_not_found = client.get("/api/v1/does-not-exist")
        assert res_not_found.status_code == 404
        assert res_not_found.json()["error"]["code"] == "http_error"


def test_sensitive_data_is_redacted_from_logs() -> None:
    raw = "Connecting with api_key=super-secret-key and postgresql+psycopg://user:secretpass@localhost:5432/db"
    redacted = _redact_text(raw)
    assert "super-secret-key" not in redacted
    assert "secretpass" not in redacted
    assert "[REDACTED]" in redacted
