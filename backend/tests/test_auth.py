"""Authentication and ownership. These tests do not call Supabase or Postgres."""

import base64
import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, insert
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import UserProfile, Workspace, auth_users
from app.main import create_app
from app.schemas.users import UserProfileWrite
from app.schemas.workspaces import WorkspaceCreate
from app.security.access import AccountStore, create_own_workspace, save_own_profile
from app.security.dependencies import get_current_user_id
from app.security.tokens import TokenRejected, issuer_for, verify_access_token

ISSUER = "https://example.supabase.co/auth/v1"
USER_A = UUID("11111111-1111-4111-8111-111111111111")
USER_B = UUID("22222222-2222-4222-8222-222222222222")
FAKE_TOKEN = "fake-access-token-value"


class MemoryStore(AccountStore):
    def __init__(self) -> None:
        self.profiles: dict[UUID, UserProfile] = {}
        self.workspaces: list[Workspace] = []

    def get_profile(self, user_id: UUID) -> UserProfile | None:
        return self.profiles.get(user_id)

    def save_profile(self, profile: UserProfile) -> UserProfile:
        self.profiles[profile.id] = profile
        return profile

    def list_workspaces(self, user_id: UUID) -> list[Workspace]:
        return [item for item in self.workspaces if item.owner_id == user_id]

    def get_workspace(self, user_id: UUID, workspace_id: UUID) -> Workspace | None:
        for item in self.workspaces:
            if item.id == workspace_id and item.owner_id == user_id:
                return item
        return None

    def add_workspace(self, workspace: Workspace) -> Workspace:
        self.workspaces.append(workspace)
        return workspace


def _token(private_key: object, *, sub: UUID = USER_A, audience: str = "authenticated", exp_delta: int = 300, issuer: str = ISSUER) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(sub),
            "aud": audience,
            "iss": issuer,
            "exp": now + timedelta(seconds=exp_delta),
            "iat": now,
        },
        private_key,
        algorithm="RS256",
    )


def test_issuer_rejects_non_supabase_hosts() -> None:
    with pytest.raises(TokenRejected):
        issuer_for("http://localhost:54321")
    assert issuer_for("https://example.supabase.co") == ISSUER


def test_verify_access_token_accepts_a_signed_token() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    token = _token(private_key)
    assert verify_access_token(token, issuer=ISSUER, key_resolver=lambda _: public_key) == USER_A


def test_verify_access_token_rejects_bad_tokens() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    samples = [
        _token(private_key, audience="anon"),
        _token(private_key, exp_delta=-30),
        _token(private_key, issuer="https://other.supabase.co/auth/v1"),
        _token(other_key),
        "not-a-token",
        "",
    ]
    for sample in samples:
        with pytest.raises(TokenRejected):
            verify_access_token(sample, issuer=ISSUER, key_resolver=lambda _: public_key)
    assert FAKE_TOKEN not in str(TokenRejected())


def test_missing_token_is_rejected_without_echoing_a_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.security.dependencies.jwks_key_resolver",
        lambda _issuer: (_ for _ in ()).throw(TokenRejected()),
    )
    client = TestClient(create_app(Settings(_env_file=None, supabase_url="https://example.supabase.co")))
    response = client.get("/me", headers={"Authorization": f"Bearer {FAKE_TOKEN}"})
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"
    assert FAKE_TOKEN not in response.text


def test_profile_and_workspace_are_scoped_to_the_token_subject() -> None:
    store = MemoryStore()
    save_own_profile(store, USER_A, UserProfileWrite(display_name="Ada"))
    create_own_workspace(store, USER_A, WorkspaceCreate(name="Ada books"))
    create_own_workspace(store, USER_B, WorkspaceCreate(name="Other books"))

    app = create_app(Settings(_env_file=None, supabase_url="https://example.supabase.co"))
    app.dependency_overrides[get_current_user_id] = lambda: USER_A
    from app.security.access import get_account_store

    app.dependency_overrides[get_account_store] = lambda: store
    client = TestClient(app)

    own = client.get("/workspaces")
    assert own.status_code == 200
    assert [item["name"] for item in own.json()] == ["Ada books"]
    assert all(item["owner_id"] == str(USER_A) for item in own.json())

    foreign_id = next(item.id for item in store.workspaces if item.owner_id == USER_B)
    hidden = client.get(f"/workspaces/{foreign_id}")
    assert hidden.status_code == 404

    rejected = client.post("/workspaces", json={"name": "Nope", "owner_id": str(USER_B)})
    assert rejected.status_code == 422
    created = client.post("/workspaces", json={"name": "Second"})
    assert created.status_code == 201
    assert created.json()["owner_id"] == str(USER_A)


def _es256_token(private_key: object, kid: str, *, sub: UUID = USER_A) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(sub),
            "aud": "authenticated",
            "iss": ISSUER,
            "exp": now + timedelta(minutes=5),
            "iat": now,
            "role": "authenticated",
        },
        private_key,
        algorithm="ES256",
        headers={"kid": kid},
    )


def _jwks(public_key: ec.EllipticCurvePublicKey, kid: str) -> dict[str, object]:
    numbers = public_key.public_numbers()

    def coordinate(value: int) -> str:
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode()

    return {
        "keys": [
            {
                "kty": "EC",
                "crv": "P-256",
                "alg": "ES256",
                "use": "sig",
                "kid": kid,
                "x": coordinate(numbers.x),
                "y": coordinate(numbers.y),
            }
        ]
    }


def test_verify_access_token_accepts_es256_from_jwks() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    kid = "test-es256-key"
    document = _jwks(private_key.public_key(), kid)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = json.dumps(document).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        from jwt import PyJWKClient

        client = PyJWKClient(f"http://127.0.0.1:{server.server_address[1]}/jwks.json")
        token = _es256_token(private_key, kid)
        resolved = verify_access_token(
            token,
            issuer=ISSUER,
            key_resolver=lambda raw: client.get_signing_key_from_jwt(raw).key,
        )
        assert resolved == USER_A
        assert token not in str(resolved)
    finally:
        server.shutdown()


def test_verify_access_token_rejects_hs256_and_unknown_keys() -> None:
    hmac_token = jwt.encode(
        {
            "sub": str(USER_A),
            "aud": "authenticated",
            "iss": ISSUER,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "test-hmac-secret",
        algorithm="HS256",
    )
    with pytest.raises(TokenRejected) as hmac_error:
        verify_access_token(hmac_token, issuer=ISSUER, key_resolver=lambda _: object())
    assert hmac_error.value.reason == "algorithm"
    assert "test-hmac-secret" not in str(hmac_error.value)

    private_key = ec.generate_private_key(ec.SECP256R1())
    token = _es256_token(private_key, "missing-kid")

    def missing_key(_token: str) -> object:
        raise TokenRejected("unknown_key")

    with pytest.raises(TokenRejected) as missing:
        verify_access_token(token, issuer=ISSUER, key_resolver=missing_key)
    assert missing.value.reason == "unknown_key"


def test_jwks_outage_is_not_a_missing_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    token = _es256_token(private_key, "any-kid")

    def fail(_issuer: str):
        def resolve(_token: str) -> object:
            raise TokenRejected("jwks_unavailable")

        return resolve

    monkeypatch.setattr("app.security.dependencies.jwks_key_resolver", fail)
    client = TestClient(create_app(Settings(_env_file=None, supabase_url="https://example.supabase.co")))
    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 503
    assert response.json()["code"] == "auth_unavailable"
    assert token not in response.text
    assert "test-hmac-secret" not in response.text


def test_profile_flush_resolves_the_auth_user_foreign_key() -> None:
    foreign_key = next(iter(UserProfile.__table__.foreign_keys))
    assert foreign_key.column.table is auth_users
    engine = create_engine(
        "sqlite://",
        execution_options={"schema_translate_map": {"auth": None}},
    )
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE users (id CHAR(32) PRIMARY KEY)")
        connection.exec_driver_sql(
            "CREATE TABLE user_profiles ("
            "id CHAR(32) PRIMARY KEY, display_name VARCHAR(120), "
            "avatar_url VARCHAR(2048), default_currency VARCHAR(3), created_at DATETIME, updated_at DATETIME)"
        )
    now = datetime.now(timezone.utc)
    with Session(engine) as session:
        session.execute(insert(auth_users).values(id=USER_A))
        session.add(
            UserProfile(
                id=USER_A,
                display_name="Ada",
                avatar_url=None,
                created_at=now,
                updated_at=now,
            )
        )
        session.commit()
        stored = session.get(UserProfile, USER_A)
        assert stored is not None
        assert stored.display_name == "Ada"
        assert session.get(UserProfile, USER_B) is None


def test_profile_id_cannot_be_chosen_by_the_client() -> None:
    store = MemoryStore()
    app = create_app(Settings(_env_file=None, supabase_url="https://example.supabase.co"))
    app.dependency_overrides[get_current_user_id] = lambda: USER_A
    from app.security.access import get_account_store

    app.dependency_overrides[get_account_store] = lambda: store
    client = TestClient(app)
    rejected = client.put("/me", json={"id": str(USER_B), "display_name": "Ada"})
    assert rejected.status_code == 422
    saved = client.put("/me", json={"display_name": "Ada"})
    assert saved.status_code == 200
    assert saved.json()["id"] == str(USER_A)
    assert store.profiles[USER_A].id == USER_A
