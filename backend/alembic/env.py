"""Alembic environment. Credentials come from application settings."""

import logging
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.database.base import Base
from app.database.connection import create_db_engine
import app.database.finance  # noqa: F401
from app.database.migration_target import check_migration_target
import app.database.models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

for _logger_name in ("sqlalchemy", "sqlalchemy.engine", "sqlalchemy.pool", "sqlalchemy.dialects"):
    logging.getLogger(_logger_name).setLevel(logging.WARNING)

target_metadata = Base.metadata


def include_object(object_, name, type_, reflected, compare_to) -> bool:
    """Keep Supabase-managed auth tables out of generated migrations."""
    schema = getattr(object_, "schema", None)
    if schema == "auth":
        return False
    table = getattr(object_, "table", None)
    return not (table is not None and getattr(table, "schema", None) == "auth")


def run_migrations_offline() -> None:
    from app.database.url import sqlalchemy_database_url

    settings = get_settings()
    if not settings.is_configured(settings.database_url) or settings.database_url is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    url = sqlalchemy_database_url(settings.database_url.get_secret_value())
    context.configure(
        url=url.render_as_string(hide_password=True),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    check_migration_target(get_settings())
    connectable = create_db_engine(get_settings())
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
