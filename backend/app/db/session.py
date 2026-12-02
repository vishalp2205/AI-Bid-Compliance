"""
SQLAlchemy engine and session factory.

Supports both Postgres (docker compose, production) and SQLite (the no-Docker
fallback). The only difference is a connect-arg SQLite needs in order to be
used from FastAPI's threadpool.
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

connect_args: dict = {}
if settings.is_sqlite:
    # SQLite objects are bound to the creating thread unless we opt out.
    connect_args["check_same_thread"] = False

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,   # transparently recycle connections dropped by the server
    future=True,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
