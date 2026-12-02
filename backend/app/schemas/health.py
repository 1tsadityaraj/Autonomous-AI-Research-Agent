"""Schemas for application and database health-check endpoints."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response schema for `GET /api/v1/health`."""

    status: str
    application: str


class DatabaseHealthResponse(BaseModel):
    """Response schema for `GET /api/v1/health/db`."""

    status: str
    database: str
    detail: str | None = None
