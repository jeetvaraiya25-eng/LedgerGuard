"""Environment configuration for the LedgerGuard API.

The documented launch directory is `backend/`. Settings are read from process
environment variables and, when present, from `backend/.env` next to this
package. Missing credential variables are left empty so the health check can
start without a database, Supabase, or Gemini.
"""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import AliasChoices, Field, PositiveInt, SecretStr, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"

DEFAULT_APP_NAME = "LedgerGuard API"
DEFAULT_APP_VERSION = "0.1.0"
DEFAULT_SERVICE_NAME = "ledgerguard-api"
DEFAULT_APP_ENV = "development"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_FRONTEND_URL = "http://localhost:3000"
DEFAULT_CORS_ORIGINS = "http://localhost:3000"
LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def _blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def parse_cors_origins(value: str) -> list[str]:
    """Split a comma-separated origin list and reject wildcard CORS."""
    origins = [item.strip() for item in value.split(",") if item.strip()]
    if not origins:
        origins = [DEFAULT_FRONTEND_URL]
    for origin in origins:
        if origin == "*":
            raise ValueError(
                "CORS_ORIGINS must list explicit origins. A wildcard origin is not allowed."
            )
        parsed = urlparse(origin)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or "*" in parsed.netloc:
            raise ValueError(
                "CORS_ORIGINS entries must be explicit http or https origins."
            )
    return origins


class Settings(BaseSettings):
    """Process configuration. Secret fields stay out of logs and API responses."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
        populate_by_name=True,
    )

    app_name: str = DEFAULT_APP_NAME
    app_version: str = DEFAULT_APP_VERSION
    app_env: str = DEFAULT_APP_ENV
    log_level: str = DEFAULT_LOG_LEVEL
    database_url: SecretStr | None = None
    supabase_url: str | None = None
    supabase_publishable_key: SecretStr | None = None
    supabase_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash"
    gemini_verifier_model: str = "gemini-3.5-flash"
    gemini_fallback_model: str = ""
    secondary_provider: str = ""
    secondary_api_key: SecretStr | None = None
    secondary_base_url: str = "https://api.openai.com/v1"
    secondary_model: str = ""
    gemini_timeout_seconds: float = 20.0
    gemini_max_output_tokens: int = 2048
    max_model_calls: PositiveInt = 8
    invalid_auth_per_minute: PositiveInt = 120
    ingress_per_minute: PositiveInt = 2400
    api_per_minute: PositiveInt = 240
    writes_per_minute: PositiveInt = 40
    expensive_per_minute: PositiveInt = 15
    workspaces_per_day: PositiveInt = 10
    records_per_day: PositiveInt = 30000
    files_per_dataset: PositiveInt = 3
    bytes_per_dataset: PositiveInt = 3000000
    records_per_dataset: PositiveInt = 5000
    runs_per_day: PositiveInt = 30
    active_per_user: PositiveInt = 3
    queue_capacity: PositiveInt = 30
    ai_window_seconds: PositiveInt = 86400
    ai_user_calls: PositiveInt = 80
    ai_global_calls: PositiveInt = 500
    ai_input_bytes: PositiveInt = 32768
    migration_project_ref: str = ""
    max_investigation_seconds: float = 45.0
    max_tool_calls: int = 4
    max_investigation_attempts: int = 1
    cors_origins: str = DEFAULT_CORS_ORIGINS
    frontend_url: str = DEFAULT_FRONTEND_URL
    chaos_experiments_enabled: bool = False
    combined_worker: bool = Field(
        default=False,
        validation_alias=AliasChoices("combined_worker", "LEDGERGUARD_COMBINED_WORKER"),
    )
    worker_poll_seconds: float = 2.0
    worker_idle_seconds: float = 15.0
    worker_heartbeat_seconds: float = 30.0

    @field_validator(
        "database_url",
        "supabase_url",
        "supabase_publishable_key",
        "supabase_key",
        "gemini_api_key",
        "secondary_api_key",
        mode="before",
    )
    @classmethod
    def empty_credential_is_unset(cls, value: object) -> object:
        if _blank(value):
            return None
        return value

    @field_validator("cors_origins", "frontend_url", "app_name", "app_version", "app_env", mode="before")
    @classmethod
    def empty_text_uses_default(cls, value: object, info: ValidationInfo) -> object:
        if not _blank(value):
            return value
        defaults = {
            "cors_origins": DEFAULT_CORS_ORIGINS,
            "frontend_url": DEFAULT_FRONTEND_URL,
            "app_name": DEFAULT_APP_NAME,
            "app_version": DEFAULT_APP_VERSION,
            "app_env": DEFAULT_APP_ENV,
        }
        return defaults[info.field_name]

    @field_validator(
        "secondary_provider",
        "secondary_model",
        "secondary_base_url",
        "gemini_fallback_model",
        mode="before",
    )
    @classmethod
    def blank_optional_provider_text(cls, value: object, info: ValidationInfo) -> object:
        if not _blank(value):
            return value
        defaults = {
            "secondary_provider": "",
            "secondary_model": "",
            "secondary_base_url": "https://api.openai.com/v1",
            "gemini_fallback_model": "",
        }
        return defaults[info.field_name]

    @field_validator(
        "gemini_model",
        "gemini_verifier_model",
        mode="before",
    )
    @classmethod
    def blank_model_uses_default(cls, value: object, info: ValidationInfo) -> object:
        if _blank(value):
            return "gemini-3.5-flash"
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        if _blank(value):
            return DEFAULT_LOG_LEVEL
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("log_level")
    @classmethod
    def known_log_level(cls, value: str) -> str:
        if value not in LOG_LEVELS:
            raise ValueError("LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR, or CRITICAL.")
        return value

    @field_validator("cors_origins")
    @classmethod
    def explicit_cors_origins(cls, value: str) -> str:
        parse_cors_origins(value)
        return value

    @field_validator("frontend_url")
    @classmethod
    def explicit_frontend_url(cls, value: str) -> str:
        parsed = urlparse(value.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("FRONTEND_URL must be an explicit http or https URL.")
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return parse_cors_origins(self.cors_origins)

    @staticmethod
    def is_configured(value: SecretStr | None) -> bool:
        return value is not None and bool(value.get_secret_value().strip())

    def model_dump(self, *args: object, **kwargs: object) -> dict[str, object]:
        data = super().model_dump(*args, **kwargs)
        for field_name in ("database_url", "supabase_publishable_key", "supabase_key", "gemini_api_key", "secondary_api_key"):
            if data.get(field_name):
                data[field_name] = "[REDACTED]"
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()
