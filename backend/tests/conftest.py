"""Keep tests independent of the developer environment."""

import pytest

APP_ENV_VARS = (
    "APP_NAME",
    "APP_VERSION",
    "APP_ENV",
    "LOG_LEVEL",
    "DATABASE_URL",
    "SUPABASE_URL",
    "SUPABASE_PUBLISHABLE_KEY",
    "SUPABASE_KEY",
    "GEMINI_API_KEY",
    "CORS_ORIGINS",
    "FRONTEND_URL",
    "LEDGERGUARD_COMBINED_WORKER",
    "LEDGERGUARD_LIVE_GEMINI",
    "RECORDS_PER_DATASET",
    "ACTIVE_PER_USER",
    "QUEUE_CAPACITY",
)


@pytest.fixture(autouse=True)
def clear_app_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in APP_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
