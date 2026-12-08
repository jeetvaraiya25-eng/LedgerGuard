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
