"""Environment-driven application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application & Server
    app_name: str = "Autonomous AI Research Agent"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_version: str = "0.1.0"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # API Rate Limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = Field(default=120, ge=5, le=10000)
    rate_limit_mutation_rpm: int = Field(default=30, ge=2, le=5000)

    # Optional Redis (reserved for multi-worker queue scaling if configured)
    redis_url: SecretStr = Field(default=SecretStr(""))

    # Database & Connection Pooling
    database_url: SecretStr = Field(
        default=SecretStr("postgresql+psycopg://postgres:postgres@localhost:5432/research_agent")
    )
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=120)
    db_pool_recycle: int = Field(default=1800, ge=60)

    # Gemini LLM Configuration (stored securely; never logged or exposed)
    gemini_api_key: SecretStr = Field(default=SecretStr(""))
    gemini_model: str = "gemini-2.5-flash"
    gemini_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    gemini_max_output_tokens: int = Field(default=4096, ge=1, le=65536)
    gemini_timeout: float = Field(default=60.0, ge=1.0, le=600.0)

    # Search API (Tavily)
    tavily_api_key: SecretStr = Field(default=SecretStr(""))
    tavily_search_depth: Literal["basic", "advanced"] = "advanced"
    tavily_max_results: int = Field(default=10, ge=1, le=20)
    tavily_timeout: float = Field(default=30.0, ge=1.0, le=180.0)
    tavily_include_raw_content: bool = True
    max_extracted_content_chars: int = Field(default=12000, ge=500, le=100000)

    # LangGraph Agent Orchestration Limits
    agent_max_concurrent_searches: int = Field(default=4, ge=1, le=10)
    agent_analysis_max_sources_per_batch: int = Field(default=8, ge=1, le=20)
    agent_quality_threshold: float = Field(default=0.70, ge=0.0, le=1.0)

    # Reporting & PDF Storage
    report_storage_backend: Literal["local", "s3"] = "local"
    report_storage_dir: Path = Path("./storage/reports")
    report_chart_dpi: int = Field(default=160, ge=72, le=300)

    # CORS
    frontend_url: str = "http://localhost:5173"
    cors_origins: list[str] = Field(default_factory=list)

    def research_depth_limits(self, depth: str) -> dict[str, int]:
        """Return `(max_iterations, max_tasks, max_queries)` limits for a depth preset."""
        presets: dict[str, dict[str, int]] = {
            "quick": {"max_iterations": 1, "max_tasks": 3, "max_queries": 6},
            "standard": {"max_iterations": 2, "max_tasks": 5, "max_queries": 12},
            "comprehensive": {"max_iterations": 3, "max_tasks": 8, "max_queries": 20},
            "deep": {"max_iterations": 3, "max_tasks": 8, "max_queries": 20},
        }
        return presets.get(depth.lower(), presets["standard"])

    @field_validator("gemini_model")
    @classmethod
    def _validate_model_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("GEMINI_MODEL must not be empty.")
        return cleaned

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return SQLAlchemy-compatible PostgreSQL URL using the psycopg driver."""
        raw = self.database_url.get_secret_value().strip()
        if raw.startswith("postgresql://"):
            return raw.replace("postgresql://", "postgresql+psycopg://", 1)
        if raw.startswith("postgres://"):
            return raw.replace("postgres://", "postgresql+psycopg://", 1)
        return raw

    @property
    def allowed_cors_origins(self) -> list[str]:
        """Return deduplicated non-wildcard list of allowed CORS origins."""
        candidates = list(self.cors_origins)
        if self.frontend_url:
            candidates.insert(0, self.frontend_url)
        if self.app_env == "development":
            candidates.extend(["http://localhost:5173", "http://127.0.0.1:5173"])

        origins: list[str] = []
        for origin in candidates:
            cleaned = origin.strip().rstrip("/")
            if cleaned and cleaned != "*" and cleaned not in origins:
                origins.append(cleaned)
        return origins


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
