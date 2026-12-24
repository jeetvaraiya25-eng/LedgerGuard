"""Require independent confirmation before opening a remote migration connection."""
import re

from app.database.url import sqlalchemy_database_url


def check_migration_target(settings):
    if not settings.database_url:
        raise RuntimeError("Migration database is missing.")
    url = sqlalchemy_database_url(settings.database_url.get_secret_value())
    host = url.host or ""
    if host in ("127.0.0.1", "::1", "localhost") and settings.app_env in ("test", "development") and not url.query.keys() - {"sslmode"}:
        return
    ref = settings.migration_project_ref
    if not (re.fullmatch("[a-z0-9]{20}", ref)
            and settings.supabase_url == f"https://{ref}.supabase.co"
            and host.endswith(".pooler.supabase.com")
            and url.username == f"postgres.{ref}"
            and url.port == 5432 and url.database == "postgres"
            and set(url.query) == {"sslmode"} and url.query["sslmode"] in ("require", "verify-ca", "verify-full")):
        raise RuntimeError("Migration target does not match the approved Supabase session pooler.")
