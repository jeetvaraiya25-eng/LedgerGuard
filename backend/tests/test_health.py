"""Health, documentation, CORS, and safe error responses."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _client(settings: Settings | None = None) -> TestClient:
    application = create_app(settings if settings is not None else Settings(_env_file=None))
    return TestClient(application)


def test_health_returns_http_200() -> None:
    response = _client().get("/health")
    assert response.status_code == 200


def test_health_service_name() -> None:
    body = _client().get("/health").json()
    assert body["service"] == "ledgerguard-api"


def test_health_version() -> None:
    body = _client().get("/health").json()
    assert body["version"] == "0.1.0"
    assert body == {
        "status": "ok",
        "service": "ledgerguard-api",
        "version": "0.1.0",
    }


def test_openapi_schema_is_accessible() -> None:
    response = _client().get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "LedgerGuard API"
    assert schema["info"]["version"] == "0.1.0"
    assert "/health" in schema["paths"]


def test_swagger_documentation_is_accessible() -> None:
    response = _client().get("/docs")
    assert response.status_code == 200
    assert "swagger" in response.text.lower()


def test_application_starts_without_provider_credentials() -> None:
    settings = Settings(
        _env_file=None,
        database_url=None,
        supabase_url=None,
        supabase_publishable_key=None,
        supabase_key=None,
        gemini_api_key=None,
    )
    response = _client(settings).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_default_cors_allows_localhost() -> None:
    response = _client().get("/health", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["access-control-allow-credentials"] == "true"


def test_multiple_cors_origins_are_supported() -> None:
    settings = Settings(
        _env_file=None,
        cors_origins="http://localhost:3000, https://ledgerguard.example",
    )
    client = _client(settings)
    for origin in ("http://localhost:3000", "https://ledgerguard.example"):
        response = client.get("/health", headers={"Origin": origin})
        assert response.headers["access-control-allow-origin"] == origin
        assert response.headers["access-control-allow-credentials"] == "true"
        assert response.headers["access-control-allow-origin"] != "*"


def test_unapproved_origin_is_not_granted_cors_access() -> None:
    response = _client().get("/health", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200
    allowed = response.headers.get("access-control-allow-origin")
    assert allowed is None
    assert allowed != "*"
    assert allowed != "https://evil.example"


def test_health_does_not_expose_sensitive_configuration() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql://ledger:db-secret-value@localhost:5432/ledgerguard",
        supabase_url="https://example.supabase.co",
        supabase_publishable_key="publishable-secret-value",
        supabase_key="legacy-secret-value",
        gemini_api_key="gemini-secret-value",
    )
    response = _client(settings).get("/health")
    assert response.status_code == 200
    body = response.text
    for secret in (
        "db-secret-value",
        "publishable-secret-value",
        "legacy-secret-value",
        "gemini-secret-value",
        "example.supabase.co",
    ):
        assert secret not in body


def test_unexpected_error_hides_internals(caplog) -> None:
    application = create_app(Settings(_env_file=None))

    @application.get("/_test/boom")
    def boom() -> None:
        raise RuntimeError("password=super-secret-value Bearer raw-token-value")

    client = TestClient(application, raise_server_exceptions=False)
    with caplog.at_level("ERROR"):
        response = client.get("/_test/boom")

    assert response.status_code == 500
    payload = response.json()
    assert payload["code"] == "internal_error"
    assert payload["message"] == "An unexpected error occurred."
    assert payload["detail"] is None
    assert "super-secret-value" not in response.text
    assert "raw-token-value" not in response.text
    assert "Traceback" not in response.text
    assert "super-secret-value" not in caplog.text
    assert "raw-token-value" not in caplog.text


def test_http_errors_keep_status_and_safe_body() -> None:
    response = _client().get("/missing")
    assert response.status_code == 404
    assert response.json() == {
        "code": "http_error",
        "message": "Not Found",
        "detail": None,
    }
