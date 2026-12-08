"""SQLAlchemy engine and sessions.

The engine is created on first use. Importing this module does not connect
and does not create tables. The configured Supabase session role is privileged
and can bypass Row Level Security. Callers must still enforce ownership before
any protected financial route exists.
"""

import hashlib
import logging
from collections.abc import Generator

import psycopg
from fastapi import Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.url import DatabaseURLError, sqlalchemy_database_url

logger = logging.getLogger(__name__)

_engines: dict[str, Engine] = {}


class DatabaseUnavailable(Exception):
    """The database is unset or did not answer.

    The text is fixed. Callers must not pass a driver error or a URL into this exception.
    """

    def __init__(self) -> None:
        super().__init__("Database is unavailable.")

    def __repr__(self) -> str:
        return "DatabaseUnavailable()"


def create_db_engine(settings: Settings) -> Engine:
    """Build or reuse a small pool. The URL is not written to the log."""
    if not settings.is_configured(settings.database_url):
        raise DatabaseUnavailable
    assert settings.database_url is not None
    try:
        url = sqlalchemy_database_url(settings.database_url.get_secret_value())
    except DatabaseURLError:
        logger.warning("Database URL was rejected before a connection was opened.")
        raise DatabaseUnavailable from None
    cache_key = hashlib.sha256(
        url.render_as_string(hide_password=False).encode("utf-8")
    ).hexdigest()
    engine = _engines.get(cache_key)
    if engine is None:
        try:
            engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_size=2,
                max_overflow=1,
                pool_timeout=10,
                pool_recycle=300,
                connect_args={"connect_timeout": 10},
                echo=False,
                hide_parameters=True,
            )
        except Exception as exc:
            logger.warning("Database engine creation failed type=%s", type(exc).__name__)
            raise DatabaseUnavailable from None
        _engines[cache_key] = engine
    return engine


def dispose_engines() -> None:
    """Close cached pools. Tests use this so connections are not reused."""
    for engine in _engines.values():
        engine.dispose()
    _engines.clear()


def check_database(settings: Settings) -> None:
    """Run ``SELECT 1``. Failures stay free of connection details."""
    try:
        engine = create_db_engine(settings)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except DatabaseUnavailable:
        raise
    except Exception as exc:
        logger.warning("Database readiness check failed type=%s", type(exc).__name__)
        raise DatabaseUnavailable from None


def get_db(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency. No profile or workspace route uses it in this phase."""
    yield from get_db_session(request.app.state.settings)


def get_db_session(settings: Settings) -> Generator[Session, None, None]:
    """Yield a session, commit on success, and always roll back failures."""
    engine = create_db_engine(settings)
    session = Session(engine)
    try:
        yield session
        session.commit()
    except Exception as exc:
        session.rollback()
        if isinstance(exc, (SQLAlchemyError, psycopg.Error, DatabaseUnavailable)):
            logger.warning("Database session failed type=%s", type(exc).__name__)
            raise DatabaseUnavailable from None
        raise
    finally:
        session.close()
