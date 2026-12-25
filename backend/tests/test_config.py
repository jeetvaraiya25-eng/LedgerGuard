"""Configuration defaults, overrides, and log redaction."""

import logging

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.logging_config import configure_logging, redact
from app.main import create_app


def test_default_configuration_loads() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_name == "LedgerGuard API"
    assert settings.app_version == "0.1.0"
    assert settings.app_env == "development"
    assert settings.log_level == "INFO"
    assert settings.frontend_url == "http://localhost:3000"
    assert settings.cors_origin_list == ["http://localhost:3000"]
    assert settings.database_url is None
    assert settings.supabase_url is None
    assert settings.supabase_publishable_key is None
    assert settings.supabase_key is None
    assert settings.gemini_api_key is None
    assert settings.combined_worker is False
    assert settings.records_per_dataset == 5000


def test_free_dataset_limit_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RECORDS_PER_DATASET", "1000")
    monkeypatch.setenv("ACTIVE_PER_USER", "1")
    monkeypatch.setenv("QUEUE_CAPACITY", "5")
    settings = Settings(_env_file=None)
    assert settings.records_per_dataset == 1000
    assert settings.active_per_user == 1
    assert settings.queue_capacity == 5
    assert settings.combined_worker is False


def test_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_NAME", "Custom LedgerGuard")
    monkeypatch.setenv("APP_VERSION", "0.2.0")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("FRONTEND_URL", "https://app.example.com")
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com,https://admin.example.com")
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.internal/ledger")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "publishable-key")
    monkeypatch.setenv("SUPABASE_KEY", "legacy-key")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")

    settings = Settings(_env_file=None)

    assert settings.app_name == "Custom LedgerGuard"
    assert settings.app_version == "0.2.0"
    assert settings.app_env == "test"
    assert settings.log_level == "DEBUG"
    assert settings.frontend_url == "https://app.example.com"
    assert settings.cors_origin_list == [
        "https://app.example.com",
        "https://admin.example.com",
    ]
    assert settings.database_url is not None
    assert settings.database_url.get_secret_value() == "postgresql://example.internal/ledger"
    assert settings.supabase_url == "https://example.supabase.co"
    assert settings.supabase_publishable_key is not None
    assert settings.supabase_publishable_key.get_secret_value() == "publishable-key"
    assert settings.supabase_key is not None
    assert settings.supabase_key.get_secret_value() == "legacy-key"
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == "gemini-key"


def test_blank_credential_values_stay_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "  ")
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    settings = Settings(_env_file=None)
    assert settings.database_url is None
    assert settings.supabase_url is None
    assert settings.gemini_api_key is None


def test_wildcard_cors_origin_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins="*")


def test_startup_log_does_not_include_secret_values(caplog: pytest.LogCaptureFixture) -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql://ledger:db-secret-value@localhost/ledgerguard",
        gemini_api_key="gemini-secret-value",
        supabase_key="legacy-secret-value",
    )
    configure_logging(settings.log_level)
    with caplog.at_level(logging.INFO):
        create_app(settings)
    assert "db-secret-value" not in caplog.text
    assert "gemini-secret-value" not in caplog.text
    assert "legacy-secret-value" not in caplog.text


def test_log_redaction_removes_tokens_passwords_and_url_secrets() -> None:
    redacted = redact(
        "Authorization: Bearer raw-token-value password=hunter2 "
        "postgresql://ledger:db-secret-value@localhost:5432/ledgerguard"
    )
    assert "raw-token-value" not in redacted
    assert "hunter2" not in redacted
    assert "db-secret-value" not in redacted
    assert "[REDACTED]" in redacted


def test_exception_and_dump_hide_fake_credentials(caplog: pytest.LogCaptureFixture) -> None:
    from pydantic import ValidationError

    fake_password = "fake-password-value"
    fake_key = "sb_publishable_fakekeyvalue"
    settings = Settings(
        _env_file=None,
        database_url=f"postgresql://ledger:{fake_password}@db.internal/ledgerguard?password={fake_password}",
        supabase_publishable_key=fake_key,
        gemini_api_key="gemini-fake-value",
    )
    rendered = f"{settings!r} {settings.model_dump()}"
    assert fake_password not in rendered
    assert fake_key not in rendered
    assert "gemini-fake-value" not in rendered
    assert settings.model_dump()["database_url"] == "[REDACTED]"

    with pytest.raises(ValidationError) as caught:
        Settings(
            _env_file=None,
            log_level="NOPE",
            database_url=f"postgresql://ledger:{fake_password}@db.internal/ledgerguard",
            supabase_publishable_key=fake_key,
        )
    assert fake_password not in str(caught.value)
    assert fake_key not in str(caught.value)

    configure_logging("DEBUG")
    assert logging.getLogger("sqlalchemy.engine").level == logging.WARNING
    assert logging.getLogger("sqlalchemy.pool").level == logging.WARNING
    logger = logging.getLogger("ledgerguard.test.credentials")
    with caplog.at_level(logging.DEBUG):
        try:
            raise RuntimeError(
                "failed "
                f"postgresql://ledger:{fake_password}@db.internal/ledgerguard "
                f"apikey={fake_key}"
            )
        except RuntimeError:
            logger.exception("database connection failed")
    assert fake_password not in caplog.text
    assert fake_key not in caplog.text
