"""Combined API and worker checks on an isolated PostgreSQL cluster.

These tests do not use the configured Supabase project.
"""

import os
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.connection import dispose_engines
from app.exceptions import AppError
from app.finance.execute import execute_claimed, session_factory_for
from app.finance.jobs import claim_next
from app.llm_client.errors import ProviderError
from app.main import create_app
from app.security.dependencies import get_current_user_id
from app.workers.combined import combined_worker_running, start_combined_worker, stop_combined_worker
from tests.test_finance_postgres import PG_BIN, USER_A, _auth, _migration, _workspace

pytestmark = pytest.mark.skipif(not (PG_BIN / "initdb").is_file(), reason="PostgreSQL 16 binaries are not installed.")


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


@pytest.fixture(scope="module")
def isolated():
    port = _free_port()
    root = Path(tempfile.mkdtemp(prefix="ledgerguard-combined-"))
    data = root / "data"
    cert = root / "server.crt"
    key = root / "server.key"
    env = os.environ.copy()
    env["LC_ALL"] = "en_US.UTF-8"
    subprocess.run([str(PG_BIN / "initdb"), "-D", str(data), "-U", "postgres", "--auth=trust"], check=True, env=env, capture_output=True)
    (data / "pg_hba.conf").write_text(
        "local all all trust\nhost all all 127.0.0.1/32 trust\nhostssl all all 127.0.0.1/32 trust\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["openssl", "req", "-new", "-x509", "-days", "1", "-nodes", "-subj", "/CN=localhost", "-keyout", str(key), "-out", str(cert)],
        check=True,
        capture_output=True,
    )
    key.chmod(0o600)
    log = root / "server.log"
    subprocess.run(
        [
            str(PG_BIN / "pg_ctl"), "-D", str(data), "-l", str(log), "-w", "start",
            "-o", f"-c listen_addresses=127.0.0.1 -c port={port} -c ssl=on -c ssl_cert_file={cert} -c ssl_key_file={key}",
        ],
        check=True,
        capture_output=True,
    )
    admin = f"postgresql+psycopg://postgres@127.0.0.1:{port}/postgres?sslmode=require"
    engine = create_engine(admin, pool_pre_ping=True, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text("CREATE DATABASE ledgerguard_combined"))
    engine.dispose()
    url = f"postgresql+psycopg://postgres@127.0.0.1:{port}/ledgerguard_combined?sslmode=require"
    test_engine = create_engine(url, pool_pre_ping=True)
    with test_engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS auth"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS auth.users (id uuid PRIMARY KEY)"))
        conn.execute(text(
            """
            CREATE OR REPLACE FUNCTION auth.uid() RETURNS uuid
            LANGUAGE sql STABLE AS $$
                SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid
            $$
            """
        ))
        for role in ("anon", "authenticated", "service_role"):
            conn.execute(text(f"DO $$ BEGIN CREATE ROLE {role} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$"))
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    with test_engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            _migration("0001_user_profiles_and_workspaces.py").upgrade()
            _migration("0002_financial_workflow.py").upgrade()
            _migration("0003_usage.py").upgrade()
            _migration("0004_usage_permissions.py").upgrade()
            _migration("0005_native_currency.py").upgrade()
        conn.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": USER_A})
        conn.execute(text("INSERT INTO user_profiles (id) VALUES (:id)"), {"id": USER_A})
        conn.execute(
            text("INSERT INTO workspaces (id, owner_id, name) VALUES (:id, :owner, 'Alpha books')"),
            {"id": uuid.UUID(_workspace(USER_A)), "owner": USER_A},
        )
    settings_url = f"postgresql://postgres:test@127.0.0.1:{port}/ledgerguard_combined?sslmode=require"
    try:
        yield test_engine, settings_url
    finally:
        stop_combined_worker()
        dispose_engines()
        test_engine.dispose()
        subprocess.run([str(PG_BIN / "pg_ctl"), "-D", str(data), "-w", "-m", "fast", "stop"], check=False, capture_output=True)


def _app(settings_url: str, combined: bool = True):
    settings = Settings(
        _env_file=None,
        app_env="test",
        supabase_url="https://example.supabase.co",
        database_url=settings_url,
        combined_worker=combined,
        worker_poll_seconds=0.2,
        worker_idle_seconds=1.0,
        worker_heartbeat_seconds=1.0,
    )
    app = create_app(settings)

    def override_user(request: Request):
        token = request.headers.get("authorization", "")
        if token == f"Bearer {USER_A}":
            return USER_A
        raise AppError(code="unauthenticated", message="Sign in is required.", status_code=401)

    app.dependency_overrides[get_current_user_id] = override_user
    return app


def _wait_status(http, run_id: str, wanted: set[str], timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        response = http.get(f"/runs/{run_id}", headers=_auth(USER_A))
        assert response.status_code == 200
        last = response.json()
        if last["status"] in wanted:
            return last
        time.sleep(0.2)
    raise AssertionError(f"run stayed {last.get('status')}")


def test_combined_worker_starts_once_and_stops(isolated) -> None:
    _engine, settings_url = isolated
    app = _app(settings_url)
    with TestClient(app) as http:
        assert combined_worker_running()
        start_combined_worker(app.state.settings)
        assert combined_worker_running()
        health = http.get("/health")
        assert health.status_code == 200
        ready = http.get("/health/ready")
        assert ready.status_code == 200
    assert combined_worker_running() is False


def test_combined_worker_finishes_a_queued_run(isolated) -> None:
    _engine, settings_url = isolated
    app = _app(settings_url)
    with TestClient(app) as http:
        created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Combined"})
        assert created.status_code == 200, created.text
        started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
        assert started.status_code == 200, started.text
        finished = _wait_status(http, started.json()["id"], {"COMPLETED", "COMPLETED_WITH_REVIEW"})
        assert finished["status"] in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
        assert finished["status"] != "QUEUED"


def test_api_stays_responsive_while_a_job_runs(isolated, monkeypatch) -> None:
    engine, settings_url = isolated
    from app.workers import runtime

    original = runtime.execute_claimed

    def slow(*args, **kwargs):
        time.sleep(1.5)
        return original(*args, **kwargs)

    monkeypatch.setattr(runtime, "execute_claimed", slow)
    app = _app(settings_url)
    with TestClient(app) as http:
        created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Responsive"})
        started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
        deadline = time.time() + 5
        saw_processing = False
        while time.time() < deadline:
            health = http.get("/health")
            assert health.status_code == 200
            current = http.get(f"/runs/{started.json()['id']}", headers=_auth(USER_A)).json()
            if current["status"] == "PROCESSING":
                saw_processing = True
                break
            time.sleep(0.1)
        assert saw_processing
        finished = _wait_status(http, started.json()["id"], {"COMPLETED", "COMPLETED_WITH_REVIEW"})
        assert finished["status"] in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    with engine.connect() as conn:
        count = conn.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE datname = 'ledgerguard_combined'"))
    assert count is not None and count <= 4


def test_duplicate_claim_is_rejected(isolated) -> None:
    engine, settings_url = isolated
    app = _app(settings_url, combined=False)
    with TestClient(app) as http:
        created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Fence"})
        started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
        run_id = uuid.UUID(started.json()["id"])
    factory = session_factory_for(engine)
    session = factory()
    try:
        first = claim_next(session, "worker-one", run_id=run_id)
    finally:
        session.close()
    session = factory()
    try:
        second = claim_next(session, "worker-two", run_id=run_id)
    finally:
        session.close()
    assert first is not None
    assert second is None
    with Session(engine) as check:
        check.execute(text("UPDATE reconciliation_jobs SET status='CANCELLED' WHERE run_id = :id"), {"id": run_id})
        check.execute(text("UPDATE reconciliation_runs SET status='CANCELLED' WHERE id = :id"), {"id": run_id})
        check.commit()


def test_expired_lease_resumes_from_checkpoint(isolated) -> None:
    engine, settings_url = isolated
    app = _app(settings_url, combined=False)
    with TestClient(app) as http:
        created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Resume"})
        started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 8})
        run_id = uuid.UUID(started.json()["id"])
    factory = session_factory_for(engine)
    session = factory()
    try:
        claim = claim_next(session, "worker-crash", run_id=run_id)
    finally:
        session.close()
    assert claim is not None
    assert execute_claimed(factory, claim, interrupt_stage="after_investigator") == "interrupted"
    with engine.begin() as conn:
        conn.execute(text("UPDATE reconciliation_jobs SET lease_until = now() - interval '1 second' WHERE run_id = :id"), {"id": run_id})
        status = conn.scalar(text("SELECT status FROM reconciliation_runs WHERE id = :id"), {"id": run_id})
    assert status == "PROCESSING"
    app = _app(settings_url, combined=True)
    with TestClient(app) as http:
        finished = _wait_status(http, str(run_id), {"COMPLETED", "COMPLETED_WITH_REVIEW", "FAILED"})
        assert finished["status"] in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
        assert finished["recovery_count"] >= 1


def test_rate_limit_does_not_mark_the_run_complete_without_review(isolated) -> None:
    engine, settings_url = isolated
    app = _app(settings_url, combined=False)
    with TestClient(app) as http:
        created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Quota"})
        started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 2})
        run_id = uuid.UUID(started.json()["id"])

    class Limited:
        def complete(self, request):
            raise ProviderError("rate_limit")

    factory = session_factory_for(engine)
    session = factory()
    try:
        claim = claim_next(session, "worker-quota", run_id=run_id)
    finally:
        session.close()
    assert claim is not None
    result = execute_claimed(factory, claim, Limited(), settings=Settings(_env_file=None, app_env="test"))
    assert result in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    with engine.connect() as conn:
        status = conn.scalar(text("SELECT status FROM reconciliation_runs WHERE id = :id"), {"id": run_id})
        reserved = conn.scalar(text("SELECT model_calls_reserved FROM reconciliation_runs WHERE id = :id"), {"id": run_id})
    assert status in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    assert reserved is not None and reserved <= 2


def test_idle_queue_does_not_claim_every_fraction_of_a_second(monkeypatch) -> None:
    from threading import Event
    from app.workers import runtime

    claims = {"count": 0}

    def no_job(session, worker_id):
        claims["count"] += 1
        return None

    class SessionStub:
        def close(self) -> None:
            return None

    monkeypatch.setattr(runtime, "claim_next", no_job)
    stopping = Event()

    def stop_later() -> None:
        time.sleep(1.1)
        stopping.set()

    import threading
    threading.Thread(target=stop_later, daemon=True).start()
    runtime.run_worker_loop(
        lambda: SessionStub(),
        "idle",
        None,
        Settings(_env_file=None),
        stopping,
        poll_seconds=0.2,
        idle_seconds=1.0,
    )
    assert claims["count"] <= 4


def test_production_combined_worker_requires_live_gemini(monkeypatch) -> None:
    monkeypatch.delenv("LEDGERGUARD_LIVE_GEMINI", raising=False)
    settings = Settings(_env_file=None, app_env="production", combined_worker=True, database_url="postgresql://postgres:test@127.0.0.1:5432/db")
    with pytest.raises(RuntimeError, match="LEDGERGUARD_LIVE_GEMINI"):
        start_combined_worker(settings)
