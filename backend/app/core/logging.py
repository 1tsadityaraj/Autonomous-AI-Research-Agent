"""Structured application logging with automatic secret redaction."""

import contextvars
import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

_REQUEST_ID_CTX: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)


def set_request_id(request_id: str | None) -> contextvars.Token[str | None]:
    """Bind request correlation ID to the active async context."""
    return _REQUEST_ID_CTX.set(request_id)


def reset_request_id(token: contextvars.Token[str | None]) -> None:
    """Restore previous request correlation context."""
    _REQUEST_ID_CTX.reset(token)

_SENSITIVE_PATTERN = re.compile(
    r"(?i)(api[_-]?key|password|secret|token|authorization)=([^\s,;]+)"
)
_DSN_CREDENTIAL_PATTERN = re.compile(r"(://[^:/@\s]+):([^/@\s]+)@")


def _redact_text(value: str) -> str:
    masked = _SENSITIVE_PATTERN.sub(r"\1=[REDACTED]", value)
    return _DSN_CREDENTIAL_PATTERN.sub(r"\1:[REDACTED]@", masked)


class SensitiveDataFilter(logging.Filter):
    """Scrubs potential API keys or database credentials from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _redact_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: _redact_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    _redact_text(arg) if isinstance(arg, str) else arg for arg in record.args
                )
        return True


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _redact_text(record.getMessage()),
        }
        request_id = _REQUEST_ID_CTX.get()
        if request_id:
            payload["request_id"] = request_id
        extra = getattr(record, "extra_fields", None)
        if isinstance(extra, dict):
            for key, val in extra.items():
                if any(
                    word in key.lower()
                    for word in ("key", "secret", "password", "token", "dsn", "database_url")
                ):
                    payload[key] = "[REDACTED]"
                else:
                    payload[key] = val
        if record.exc_info:
            payload["exception"] = _redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(log_level: str = "INFO") -> None:
    """Configure root logger with structured JSON formatting and secret filtering."""
    level = getattr(logging, log_level.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredJsonFormatter())
    handler.addFilter(SensitiveDataFilter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    for noisy in ("uvicorn.access", "sqlalchemy.engine"):
        logging.getLogger(noisy).setLevel(max(level, logging.WARNING))


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""
    return logging.getLogger(name)
