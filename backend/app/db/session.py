"""SQLAlchemy engine, SessionLocal, connection pooling, and FastAPI DB dependency."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


def create_db_engine(settings: Settings | None = None) -> Engine:
    """Create a SQLAlchemy Engine with PostgreSQL connection pooling."""
    cfg = settings or get_settings()
    url = cfg.sqlalchemy_database_url
    kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
        "future": True,
    }
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = cfg.db_pool_size
        kwargs["max_overflow"] = cfg.db_max_overflow
        kwargs["pool_timeout"] = cfg.db_pool_timeout
        kwargs["pool_recycle"] = cfg.db_pool_recycle

    return create_engine(url, **kwargs)


engine: Engine = create_db_engine()

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a request-scoped SQLAlchemy Session and close it after completion."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_database_connection(db: Session) -> bool:
    """Execute `SELECT 1` to confirm database connectivity."""
    db.execute(text("SELECT 1"))
    return True
