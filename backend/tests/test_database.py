"""Database URL, sessions, and readiness. These tests do not open PostgreSQL."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.database.connection import (
    DatabaseUnavailable,
    check_database,
    create_db_engine,
    get_db_session,
)
from app.database.url import sqlalchemy_database_url
from app.main import create_app

MIGRATION_PATH = (
    Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0001_user_profiles_and_workspaces.py"
)


def test_database_url_normalization() -> None:
    url = sqlalchemy_database_url(
        "postgresql://ledger:p%40ss@db.internal:5432/ledgerguard?application_name=ledgerguard"
    )
    assert url.drivername == "postgresql+psycopg"
    assert url.username == "ledger"
    assert url.password == "p@ss"
    assert url.host == "db.internal"
    assert url.port == 5432
    assert url.database == "ledgerguard"
    assert url.query["sslmode"] == "require"
    assert url.query["application_name"] == "ledgerguard"


def test_existing_strict_sslmode_is_preserved() -> None:
    url = sqlalchemy_database_url(
        "postgresql+psycopg://ledger:secret@db.internal/ledgerguard?sslmode=verify-full"
    )
    assert url.drivername == "postgresql+psycopg"
    assert url.query["sslmode"] == "verify-full"


def test_weak_sslmode_is_replaced() -> None:
    url = sqlalchemy_database_url(
        "postgres://ledger:secret@db.internal/ledgerguard?sslmode=disable"
    )
    assert url.query["sslmode"] == "require"


def test_encoded_password_is_preserved() -> None:
    url = sqlalchemy_database_url("postgresql://ledger:%5Bsecret%5D@db.internal/ledgerguard")
    assert url.password == "[secret]"


def test_missing_database_configuration() -> None:
    settings = Settings(_env_file=None)
    with pytest.raises(DatabaseUnavailable):
        create_db_engine(settings)


def test_invalid_database_url_does_not_connect() -> None:
    settings = Settings(_env_file=None, database_url="not-a-database-url")
    with pytest.raises(DatabaseUnavailable):
        create_db_engine(settings)


def test_database_failure_is_hidden(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    class BrokenConnection:
        def connect(self) -> None:
            raise RuntimeError("postgresql://user:db-secret-value@db.internal/ledger")

    monkeypatch.setattr(
        "app.database.connection.create_db_engine",
        lambda settings: BrokenConnection(),
    )
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:db-secret-value@db.internal:5432/ledger",
    )
    with caplog.at_level("WARNING"):
        with pytest.raises(DatabaseUnavailable):
            check_database(settings)
    assert "db-secret-value" not in caplog.text
    assert "db.internal" not in caplog.text


def test_session_commits_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []

    class FakeSession:
        def commit(self) -> None:
            events.append("commit")

        def rollback(self) -> None:
            events.append("rollback")

        def close(self) -> None:
            events.append("close")

    monkeypatch.setattr("app.database.connection.Session", lambda engine: FakeSession())
    monkeypatch.setattr("app.database.connection.create_db_engine", lambda settings: object())
    settings = Settings(_env_file=None, database_url="postgresql://user:pass@localhost:5432/db")
    generator = get_db_session(settings)
    next(generator)
    with pytest.raises(StopIteration):
        next(generator)
    assert events == ["commit", "close"]


def test_session_rolls_back_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []

    class FakeSession:
        def commit(self) -> None:
            events.append("commit")

        def rollback(self) -> None:
            events.append("rollback")

        def close(self) -> None:
            events.append("close")

    monkeypatch.setattr("app.database.connection.Session", lambda engine: FakeSession())
    monkeypatch.setattr("app.database.connection.create_db_engine", lambda settings: object())
    settings = Settings(_env_file=None, database_url="postgresql://user:pass@localhost:5432/db")
    generator = get_db_session(settings)
    next(generator)
    with pytest.raises(RuntimeError):
        generator.throw(RuntimeError("request failed"))
    assert events == ["rollback", "close"]


def test_readiness_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.routes.health.check_database", lambda settings: None)
    response = TestClient(create_app(Settings(_env_file=None))).get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_readiness_failure_hides_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(settings: Settings) -> None:
        raise DatabaseUnavailable

    monkeypatch.setattr("app.routes.health.check_database", fail)
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:db-secret-value@db.internal:5432/ledger",
    )
    response = TestClient(create_app(settings)).get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "disconnected"}
    assert "db-secret-value" not in response.text
    assert "db.internal" not in response.text
    assert "Traceback" not in response.text


def test_readiness_without_credentials() -> None:
    response = TestClient(create_app(Settings(_env_file=None))).get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "disconnected"}


def test_liveness_stays_available_without_database() -> None:
    response = TestClient(create_app(Settings(_env_file=None))).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_migration_declares_rls_and_does_not_change_auth_tables() -> None:
    source = MIGRATION_PATH.read_text()
    assert "ENABLE ROW LEVEL SECURITY" in source
    assert "FORCE ROW LEVEL SECURITY" in source
    assert "auth.uid()" in source
    assert "REFERENCES auth.users" in source or '["auth.users.id"]' in source
    assert "REVOKE ALL ON TABLE user_profiles FROM anon" in source
    assert "REVOKE ALL ON TABLE workspaces FROM anon" in source
    assert "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE user_profiles TO authenticated" in source
    assert "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE workspaces TO authenticated" in source
    assert "REVOKE TRUNCATE, TRIGGER, REFERENCES ON TABLE user_profiles FROM service_role" in source
    assert "REVOKE TRUNCATE, TRIGGER, REFERENCES ON TABLE workspaces FROM service_role" in source
    lowered = source.lower()
    assert "drop table auth" not in lowered
    assert "alter table auth.users" not in lowered
    assert "truncate table" not in lowered
    assert "password" not in lowered
