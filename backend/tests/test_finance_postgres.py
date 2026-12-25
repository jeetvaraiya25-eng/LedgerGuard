"""PostgreSQL workflow, isolation, and concurrency tests.

These tests start a temporary local cluster. They do not use the configured
Supabase project or a personal account.
"""

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings
from app.exceptions import AppError
from app.finance.attempts import ReservingProvider
from app.finance.execute import execute_claimed, session_factory_for
from app.finance.jobs import claim_next
from app.finance.persist import mark_failed
from app.llm_client.types import ModelRequest
from app.main import create_app
from app.routes.finance import get_finance_session
from app.security.dependencies import get_current_user_id
from pydantic import BaseModel

def _pg_bin() -> Path:
    """Find PostgreSQL 16 binaries on macOS (Homebrew), Linux, or via LEDGERGUARD_PG_BIN."""
    candidates = [os.environ.get("LEDGERGUARD_PG_BIN", ""), "/opt/homebrew/opt/postgresql@16/bin", "/usr/local/opt/postgresql@16/bin", "/usr/lib/postgresql/16/bin"]
    found = shutil.which("initdb")
    if found:
        candidates.append(str(Path(found).parent))
    for candidate in candidates:
        if candidate and (Path(candidate) / "initdb").is_file():
            return Path(candidate)
    return Path(candidates[1])


PG_BIN = _pg_bin()
USER_A = uuid.UUID("00000000-0000-4000-8000-0000000000a1")
USER_B = uuid.UUID("00000000-0000-4000-8000-0000000000b2")
BACKEND = Path(__file__).resolve().parents[1]


pytestmark = pytest.mark.skipif(not (PG_BIN / "initdb").is_file(), reason="PostgreSQL 16 binaries are not installed.")


class _Tiny(BaseModel):
    value: str = "ok"


def _migration(name: str):
    path = BACKEND / "alembic" / "versions" / name
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


@pytest.fixture(scope="module")
def postgres():
    if os.environ.get("LEDGERGUARD_SKIP_PG") == "1":
        pytest.skip("PostgreSQL fixture disabled")
    port = _free_port()
    root = tempfile.mkdtemp(prefix="ledgerguard-pg-")
    data = Path(root) / "data"
    env = os.environ.copy()
    env["LC_ALL"] = "en_US.UTF-8"
    subprocess.run([str(PG_BIN / "initdb"), "-D", str(data), "-U", "postgres", "--auth=trust"], check=True, env=env, capture_output=True)
    (data / "pg_hba.conf").write_text(
        "local all all trust\nhost all all 127.0.0.1/32 trust\nhost all all ::1/128 trust\n",
        encoding="utf-8",
    )
    log = Path(root) / "server.log"
    subprocess.run(
        [str(PG_BIN / "pg_ctl"), "-D", str(data), "-l", str(log), "-w", "start", "-o", f"-c listen_addresses=127.0.0.1 -c port={port}"],
        check=True,
        capture_output=True,
    )
    started = True
    test_engine = None
    try:
        admin = f"postgresql+psycopg://postgres@127.0.0.1:{port}/postgres?sslmode=disable"
        engine = create_engine(admin, pool_pre_ping=True, isolation_level="AUTOCOMMIT")
        with engine.connect() as conn:
            conn.execute(text("CREATE DATABASE ledgerguard_test"))
        engine.dispose()
        url = f"postgresql+psycopg://postgres@127.0.0.1:{port}/ledgerguard_test?sslmode=disable"
        test_engine = create_engine(url, pool_pre_ping=True)
        with test_engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS auth"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS auth.users (id uuid PRIMARY KEY)"))
            conn.execute(
                text(
                    """
                    CREATE OR REPLACE FUNCTION auth.uid() RETURNS uuid
                    LANGUAGE sql STABLE AS $$
                        SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid
                    $$
                    """
                )
            )
            for role in ("anon", "authenticated", "service_role"):
                conn.execute(
                    text(
                        f"DO $$ BEGIN CREATE ROLE {role} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$"
                    )
                )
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
            params = {
                "a": USER_A,
                "b": USER_B,
                "wa": uuid.UUID("00000000-0000-4000-8000-0000000000aa"),
                "wb": uuid.UUID("00000000-0000-4000-8000-0000000000bb"),
            }
            conn.execute(text("INSERT INTO auth.users (id) VALUES (:a), (:b)"), params)
            conn.execute(text("INSERT INTO user_profiles (id) VALUES (:a), (:b)"), params)
            conn.execute(
                text(
                    """
                    INSERT INTO workspaces (id, owner_id, name) VALUES
                        (:wa, :a, 'Alpha books'),
                        (:wb, :b, 'Beta books')
                    """
                ),
                params,
            )
        yield test_engine
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if started:
            subprocess.run(
                [str(PG_BIN / "pg_ctl"), "-D", str(data), "-w", "-m", "fast", "stop"],
                check=False,
                capture_output=True,
            )


@pytest.fixture()
def client(postgres):
    factory = session_factory_for(postgres)
    settings = Settings(
        _env_file=None,
        supabase_url="https://example.supabase.co",
        chaos_experiments_enabled=True,
        database_url="postgresql://postgres@127.0.0.1/ledgerguard_test",
    )
    app = create_app(settings)
    app.state.session_factory = factory

    def override_user(request: Request):
        token = request.headers.get("authorization", "")
        if token == f"Bearer {USER_A}":
            return USER_A
        if token == f"Bearer {USER_B}":
            return USER_B
        raise AppError(code="unauthenticated", message="Sign in is required.", status_code=401)

    def override_session():
        session = factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_current_user_id] = override_user
    app.dependency_overrides[get_finance_session] = override_session
    with TestClient(app) as test_client:
        yield test_client, factory
    # Interrupted-worker cases deliberately leave active jobs in the shared test cluster.
    with postgres.begin() as conn:
        conn.execute(text("UPDATE reconciliation_jobs SET status='CANCELLED' WHERE status IN ('QUEUED','RUNNING')"))
        conn.execute(text("UPDATE reconciliation_runs SET status='CANCELLED' WHERE status IN ('QUEUED','PROCESSING')"))


def _auth(user: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {user}"}


def _workspace(user: uuid.UUID) -> str:
    return "00000000-0000-4000-8000-0000000000aa" if user == USER_A else "00000000-0000-4000-8000-0000000000bb"


def test_migration_keeps_profiles_and_rejects_audit_changes(postgres) -> None:
    with Session(postgres) as session:
        assert session.scalar(text("SELECT to_regclass('public.user_profiles')")) == "user_profiles"
        assert session.scalar(text("SELECT to_regclass('public.financial_records')")) == "financial_records"
        policies = session.scalar(text("SELECT count(*) FROM pg_policies WHERE tablename = 'audit_events'"))
        assert policies == 1
    module = _migration("0002_financial_workflow.py")
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    with postgres.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            module.downgrade()
        assert conn.scalar(text("SELECT to_regclass('public.user_profiles')")) == "user_profiles"
        assert conn.scalar(text("SELECT to_regclass('public.financial_records')")) is None
        with Operations.context(ctx):
            module.upgrade()
        # 0002 recreates financial tables without later revisions.
        conn.execute(
            text(
                "ALTER TABLE financial_datasets "
                "ADD COLUMN IF NOT EXISTS currency VARCHAR(3) NOT NULL DEFAULT 'USD'"
            )
        )
        conn.execute(text("ALTER TABLE financial_datasets DROP CONSTRAINT IF EXISTS financial_datasets_currency"))
        conn.execute(
            text(
                "ALTER TABLE financial_datasets ADD CONSTRAINT financial_datasets_currency "
                "CHECK (currency IN ('USD', 'INR', 'EUR', 'GBP', 'AED', 'SGD', 'CAD', 'AUD'))"
            )
        )
        conn.execute(text("ALTER TABLE financial_records DROP CONSTRAINT IF EXISTS financial_records_currency"))
        conn.execute(
            text(
                "ALTER TABLE financial_records ADD CONSTRAINT financial_records_currency "
                "CHECK (currency IN ('USD', 'INR', 'EUR', 'GBP', 'AED', 'SGD', 'CAD', 'AUD'))"
            )
        )


def test_two_user_workflow_review_and_summary(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Demo"})
    assert created.status_code == 200, created.text
    dataset_id = created.json()["id"]
    assert created.json()["record_count"] == 6
    assert "labels" not in created.json()
    denied = http.get(f"/datasets/{dataset_id}", headers=_auth(USER_B))
    assert denied.status_code == 404
    spoofed = http.post(
        f"/workspaces/{_workspace(USER_A)}/datasets",
        headers=_auth(USER_A),
        json={"name": "Nope", "owner_id": str(USER_B)},
    )
    assert spoofed.status_code == 422
    started = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 8})
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "QUEUED"
    hidden = http.get(f"/runs/{started.json()['id']}", headers=_auth(USER_B))
    assert hidden.status_code == 404
    session = factory()
    try:
        claim = claim_next(session, "worker-a", run_id=uuid.UUID(started.json()["id"]))
    finally:
        session.close()
    assert claim is not None
    assert execute_claimed(factory, claim) in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    decisions = http.get(f"/runs/{claim.run_id}/decisions", headers=_auth(USER_A))
    assert decisions.status_code == 200
    body = decisions.json()["items"]
    assert any(item["authorization_source"] == "automatic" and item["auto_resolved"] for item in body)
    assert all(item["record_id"] for item in http.get(f"/datasets/{dataset_id}/records", headers=_auth(USER_A), params={"page_size": 100}).json()["items"])
    record_ids = {row["record_id"] for item in body for row in [{"record_id": record_id} for record_id in item["record_ids"]]}
    stored = {item["record_id"] for item in http.get(f"/datasets/{dataset_id}/records", headers=_auth(USER_A), params={"page_size": 100}).json()["items"]}
    assert stored == record_ids
    reviews = http.get(f"/runs/{claim.run_id}/reviews", headers=_auth(USER_A))
    assert reviews.status_code == 200
    review = reviews.json()["items"][0]
    assert review["invoice_record_ids"] == ["demo-invoice-200"]
    assert review["decision_comment"] is None
    other = http.get(f"/reviews/{review['id']}", headers=_auth(USER_B))
    assert other.status_code == 404
    assert http.get(f"/workspaces/{_workspace(USER_A)}/summary", headers=_auth(USER_B)).status_code == 404
    denied_decision = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_B),
        json={"action": "reject", "comment": "Cross-account decision must be blocked."},
    )
    assert denied_decision.status_code == 404
    rejected = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_A),
        json={
            "action": "approve",
            "comment": "This amount is intentionally too large.",
            "allocation_record_ids": ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
            "allocation_invoice_ids": ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
            "allocation_amounts": [999999, 999999, 999999],
        },
    )
    assert rejected.status_code == 422
    assert rejected.json()["code"] == "integrity_rejected"
    approved = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_A),
        json={
            "action": "approve",
            "comment": "Supplier confirmed this partial payment.",
            "allocation_record_ids": ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
            "allocation_invoice_ids": ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
            "allocation_amounts": [4000, 4000, 4000],
        },
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["human_authorized"] is True
    assert approved.json()["auto_resolved"] is False
    saved = http.get(f"/reviews/{review['id']}", headers=_auth(USER_A))
    assert saved.status_code == 200
    assert saved.json()["decision_comment"] == "Supplier confirmed this partial payment."
    assert saved.json()["decision_action"] == "approve"
    assert saved.json()["invoice_record_ids"] == ["demo-invoice-200"]
    assert http.get(f"/reviews/{review['id']}", headers=_auth(USER_B)).status_code == 404
    allocations = http.get(f"/runs/{claim.run_id}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"]
    human = next(item for item in allocations if item["human_authorized"])
    assert human["authorized_allocation_cents"] == 4000
    repeated = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_A),
        json={"action": "reject", "comment": "Trying to decide this review again."},
    )
    assert repeated.status_code == 409
    audit = http.get(f"/workspaces/{_workspace(USER_A)}/audit", headers=_auth(USER_A))
    assert audit.status_code == 200
    kinds = {item["event_type"] for item in audit.json()["items"]}
    assert {"dataset_created", "run_created", "worker_claimed", "review_created", "human_authorization", "run_completed"} <= kinds
    leaked = http.get(f"/workspaces/{_workspace(USER_A)}/audit", headers=_auth(USER_B))
    assert leaked.status_code == 404
    summary = http.get(f"/workspaces/{_workspace(USER_A)}/summary", headers=_auth(USER_A))
    assert summary.status_code == 200
    totals = summary.json()
    assert totals["dataset_count"] >= 1
    assert totals["authorized_automatic"] >= 1
    assert totals["human_authorized"] >= 1
    assert totals["authorized_allocation_cents"] == 9000
    human_audit = next(item for item in audit.json()["items"] if item["event_type"] == "human_authorization")
    assert human_audit["actor_type"] == "user"
    assert human_audit["actor_id"] == str(USER_A)
    assert totals["record_count"] == 6
    assert "bank_statement" not in totals
    empty = http.get(f"/workspaces/{_workspace(USER_B)}/summary", headers=_auth(USER_B))
    assert empty.status_code == 200
    assert empty.json()["dataset_count"] == 0
    assert empty.json()["outstanding_cents"] == 0
    events = http.get(f"/runs/{claim.run_id}/events", headers=_auth(USER_A))
    assert events.status_code == 200
    assert events.json()["items"]
    with http.stream("GET", f"/runs/{claim.run_id}/events/stream", headers={**_auth(USER_A), "Last-Event-ID": "0"}) as response:
        streamed = "".join(response.iter_text())
    assert "id: " in streamed
    with http.stream("GET", f"/runs/{claim.run_id}/events/stream", headers={**_auth(USER_B)}) as response:
        assert response.status_code == 404


def test_append_only_rls_and_source_immutability(postgres) -> None:
    with Session(postgres) as session:
        session.execute(
            text(
                """
                INSERT INTO audit_events (workspace_id, actor_type, event_type, resource_type, metadata)
                VALUES ('00000000-0000-4000-8000-0000000000aa', 'system', 'dataset_created', 'dataset', '{}'::jsonb)
                """
            )
        )
        session.commit()
        with pytest.raises(SQLAlchemyError):
            session.execute(text("UPDATE audit_events SET event_type = 'changed'"))
            session.commit()
        session.rollback()
        with pytest.raises(SQLAlchemyError):
            session.execute(text("DELETE FROM audit_events"))
            session.commit()
        session.rollback()
        try:
            session.execute(text("SET ROLE authenticated"))
            session.execute(text("SELECT set_config('request.jwt.claim.sub', :sub, true)"), {"sub": str(USER_B)})
            visible = session.scalar(text("SELECT count(*) FROM financial_datasets"))
            assert visible == 0
            with pytest.raises(SQLAlchemyError):
                session.execute(
                    text(
                        """
                        INSERT INTO audit_events (workspace_id, actor_type, event_type, resource_type)
                        VALUES ('00000000-0000-4000-8000-0000000000aa', 'user', 'dataset_created', 'dataset')
                        """
                    )
                )
                session.commit()
            session.rollback()
        finally:
            session.execute(text("RESET ROLE"))


def test_duplicate_claim_and_stale_worker(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Queue"})
    dataset_id = created.json()["id"]
    http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 4})
    first = factory()
    second = factory()
    try:
        claim = claim_next(first, "worker-a")
        assert claim is not None
        again = claim_next(second, "worker-b")
        assert again is None or again.job_id != claim.job_id
    finally:
        first.close()
        second.close()
    with Session(postgres_engine(factory)) as session:
        session.execute(
            text("UPDATE reconciliation_jobs SET lease_until = now() - interval '1 minute' WHERE id = :id"),
            {"id": claim.job_id},
        )
        session.commit()
    recovered = factory()
    try:
        nxt = claim_next(recovered, "worker-b")
    finally:
        recovered.close()
    assert nxt is not None
    assert nxt.fence == claim.fence + 1
    from types import SimpleNamespace

    from app.finance.persist import persist_result

    saving = factory()
    try:
        outcome = persist_result(
            saving,
            claim,
            SimpleNamespace(decisions=[], events=[], resilience_events=[], processing_mode="NORMAL"),
            {"bank_statement": [], "ledger": [], "invoice": []},
        )
    finally:
        saving.close()
    assert outcome == "stale_worker"


def postgres_engine(factory):
    session = factory()
    bind = session.get_bind()
    session.close()
    return bind


def test_model_attempt_reservation_survives_interruption(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Budget"})
    started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 1})
    run_id = uuid.UUID(started.json()["id"])
    calls = {"count": 0}

    class Inner:
        def complete(self, request):
            calls["count"] += 1
            raise RuntimeError("dispatch_failed")

    provider = ReservingProvider(Inner(), factory, run_id, 1)
    request = ModelRequest("fake", "system", {}, _Tiny, 1, 16, "investigator")
    with pytest.raises(RuntimeError):
        provider.complete(request)
    assert calls["count"] == 1
    with Session(postgres_engine(factory)) as session:
        status = session.scalar(text("SELECT status FROM model_attempts WHERE run_id = :id"), {"id": run_id})
        reserved = session.scalar(text("SELECT model_calls_reserved FROM reconciliation_runs WHERE id = :id"), {"id": run_id})
    assert status == "FAILED"
    assert reserved == 1
    with pytest.raises(Exception) as caught:
        provider.complete(request)
    assert getattr(caught.value, "category", "") == "budget_exhausted"
    assert calls["count"] == 1


def test_process_kill_keeps_reserved_attempt(client) -> None:
    import multiprocessing

    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Kill"})
    started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 1})
    run_id = started.json()["id"]
    url = str(postgres_engine(factory).url.render_as_string(hide_password=False))
    ctx = multiprocessing.get_context("spawn")
    process = ctx.Process(target=_sleep_after_reserve, args=(url, run_id))
    process.start()
    deadline = time.monotonic() + 15
    status = None
    while time.monotonic() < deadline:
        with Session(postgres_engine(factory)) as session:
            status = session.scalar(text("SELECT status FROM model_attempts WHERE run_id = :id"), {"id": run_id})
        if status == "RESERVED":
            break
        time.sleep(0.1)
    process.kill()
    process.join(5)
    assert status == "RESERVED"
    with Session(postgres_engine(factory)) as session:
        still = session.scalar(text("SELECT status FROM model_attempts WHERE run_id = :id"), {"id": run_id})
    assert still == "RESERVED"


def _sleep_after_reserve(url: str, run_id: str) -> None:
    import time as sleeper

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.finance.attempts import ReservingProvider
    from app.llm_client.types import ModelRequest
    from pydantic import BaseModel

    class Tiny(BaseModel):
        value: str = "ok"

    class Sleep:
        def complete(self, request):
            sleeper.sleep(30)

    engine = create_engine(url)
    provider = ReservingProvider(Sleep(), lambda: Session(engine), uuid.UUID(run_id), 1)
    provider.complete(ModelRequest("fake", "system", {}, Tiny, 1, 16, "investigator"))


def test_checkpoint_resume_and_bad_grant(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Recover"})
    started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 8})
    run_id = uuid.UUID(started.json()["id"])
    session = factory()
    try:
        claim = claim_next(session, "worker-recover", run_id=run_id)
    finally:
        session.close()
    assert execute_claimed(factory, claim, interrupt_stage="after_investigator") == "interrupted"
    with Session(postgres_engine(factory)) as check:
        version = check.scalar(text("SELECT max(version) FROM run_checkpoints WHERE run_id = :id"), {"id": claim.run_id})
        status = check.scalar(text("SELECT status FROM reconciliation_runs WHERE id = :id"), {"id": claim.run_id})
    assert version is not None and version >= 1
    assert status == "PROCESSING"
    started = time.perf_counter()
    assert execute_claimed(factory, claim) in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    print("PHASE12_RECOVERY_MS", round((time.perf_counter() - started) * 1000, 3))
    with Session(postgres_engine(factory)) as check:
        try:
            check.execute(
                text(
                    """
                    INSERT INTO run_checkpoints (run_id, workspace_id, checkpoint_id, version, fingerprint, payload)
                    VALUES (:run_id, :workspace_id, 'ckpt-stale', 1, 'abc', '{"schema_version":"checkpoint-v1"}'::jsonb)
                    """
                ),
                {"run_id": claim.run_id, "workspace_id": claim.workspace_id},
            )
            check.commit()
            inserted = True
        except SQLAlchemyError:
            check.rollback()
            inserted = False
    assert inserted is False


def test_concurrent_review_decisions(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Race"})
    started = http.post(f"/datasets/{created.json()['id']}/runs", headers=_auth(USER_A), json={"model_call_limit": 8})
    run_id = uuid.UUID(started.json()["id"])
    session = factory()
    try:
        claim = claim_next(session, "worker-race", run_id=run_id)
    finally:
        session.close()
    assert execute_claimed(factory, claim) == "COMPLETED_WITH_REVIEW"
    review_id = http.get(f"/runs/{run_id}/reviews", headers=_auth(USER_A)).json()["items"][0]["id"]
    proposal = {
        "allocation_record_ids": ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
        "allocation_invoice_ids": ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
        "allocation_amounts": [4000, 4000, 4000],
    }
    barrier = threading.Barrier(2)
    results: list[int] = []

    def submit() -> None:
        from app.finance.review_flow import decide_review

        local = factory()
        try:
            barrier.wait()
            decide_review(
                local,
                USER_A,
                uuid.UUID(review_id),
                "approve",
                "Supplier confirmed this partial payment.",
                proposal,
            )
            local.commit()
            results.append(200)
        except AppError as exc:
            local.rollback()
            results.append(exc.status_code)
        finally:
            local.close()

    threads = [threading.Thread(target=submit), threading.Thread(target=submit)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [200, 409]


def test_ingestion_rejects_bad_rows_and_keeps_descriptions(client) -> None:
    http, _factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets", headers=_auth(USER_A), json={"name": "Upload"})
    dataset_id = created.json()["id"]
    malicious = (
        "record_id,amount,currency,booked_on,counterparty,reference,description,direction,account_id\n"
        "bank-sql,10.00,USD,2026-03-01,Northwind Supplies,INV-1,Robert'); DROP TABLE financial_records;--,debit,SYN-100\n"
    ).encode()
    response = http.post(
        f"/datasets/{dataset_id}/files",
        headers=_auth(USER_A),
        data={"source_type": "bank_statement"},
        files={"file": ("statement.csv", malicious, "text/csv")},
    )
    assert response.status_code == 200, response.text
    records = http.get(f"/datasets/{dataset_id}/records", headers=_auth(USER_A)).json()["items"]
    assert "DROP TABLE" in records[0]["description"]
    bad = http.post(
        f"/datasets/{dataset_id}/files",
        headers=_auth(USER_A),
        data={"source_type": "bank_statement"},
        files={"file": ("../evil.csv", malicious, "text/csv")},
    )
    assert bad.status_code == 422
    huge = http.post(
        f"/datasets/{dataset_id}/files",
        headers=_auth(USER_A),
        data={"source_type": "ledger"},
        files={"file": ("ledger.csv", b"x" * 1_000_001, "text/csv")},
    )
    assert huge.status_code == 422
    with Session(postgres_engine(_factory)) as session:
        assert session.scalar(text("SELECT to_regclass('public.financial_records')")) == "financial_records"


def test_performance_measurements(client) -> None:
    http, factory = client
    durations = {}
    for count in (99, 999):
        started = time.perf_counter()
        created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets", headers=_auth(USER_A), json={"name": f"Perf {count}"})
        dataset_id = created.json()["id"]
        for source, direction, account in (
            ("bank_statement", "debit", ",SYN-100"),
            ("ledger", "credit", ""),
            ("invoice", "credit", ""),
        ):
            lines = ["record_id,amount,currency,booked_on,counterparty,reference,description,direction" + (",account_id" if account else "")]
            for index in range(count // 3):
                lines.append(
                    f"perf-{source[:1]}-{count}-{index},10.00,USD,2026-03-01,Northwind Supplies,INV-{count}-{index},Synthetic payment,{direction}{account}"
                )
            payload = ("\n".join(lines) + "\n").encode()
            name = "statement.csv" if source == "bank_statement" else f"{source}.csv"
            response = http.post(
                f"/datasets/{dataset_id}/files",
                headers=_auth(USER_A),
                data={"source_type": source},
                files={"file": (name, payload, "text/csv")},
            )
            assert response.status_code == 200, response.text
        durations[f"ingest_{count}"] = round((time.perf_counter() - started) * 1000, 3)
        started = time.perf_counter()
        run = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
        assert run.status_code == 200
        durations[f"run_create_{count}"] = round((time.perf_counter() - started) * 1000, 3)
        started = time.perf_counter()
        session = factory()
        try:
            claim = claim_next(session, f"perf-{count}", run_id=uuid.UUID(run.json()["id"]))
        finally:
            session.close()
        durations[f"claim_{count}"] = round((time.perf_counter() - started) * 1000, 3)
        started = time.perf_counter()
        status = execute_claimed(factory, claim)
        durations[f"reconcile_{count}"] = round((time.perf_counter() - started) * 1000, 3)
        assert status in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
        started = time.perf_counter()
        summary = http.get(f"/workspaces/{_workspace(USER_A)}/summary", headers=_auth(USER_A))
        durations[f"summary_{count}"] = round((time.perf_counter() - started) * 1000, 3)
        assert summary.status_code == 200
    print("PHASE12_TIMING " + json.dumps(durations))


def _sample_id(http, user=USER_B):
    response = http.post(f"/workspaces/{_workspace(user)}/datasets/sample", headers=_auth(user), json={"name": "Synthetic"})
    assert response.status_code == 200
    return response.json()["id"]


def test_racing_submission_and_ownership(client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app.config import get_settings
    http, _ = client
    dataset = _sample_id(http)
    endpoint = f"/datasets/{dataset}/runs"
    payload = {"request_id": str(uuid.uuid4()), "model_call_limit": 40}

    def submit(_):
        return http.post(endpoint, headers=_auth(USER_B), json=payload).json()

    with ThreadPoolExecutor(4) as threads:
        results = list(threads.map(submit, range(4)))
    assert len({r["id"] for r in results}) == 1
    assert sum(bool(r.get("reused")) for r in results) == 3
    run = results[0]["id"]
    assert results[0]["model_calls_limit"] == 8
    for url in [f"/datasets/{dataset}/records", f"/datasets/{dataset}/run-notice", f"/runs/{run}/events", f"/runs/{run}/reviews",
                f"/runs/{run}/decisions", f"/workspaces/{_workspace(USER_B)}/audit"]:
        assert http.get(url, headers=_auth(USER_A)).status_code == 404
    assert http.post(f"/runs/{run}/cancel", headers=_auth(USER_A)).status_code == 404
    second = _sample_id(http)
    monkeypatch.setattr(get_settings(), "active_per_user", 1)
    rejected = http.post(f"/datasets/{second}/runs", headers=_auth(USER_B), json={})
    assert rejected.status_code == 429 and int(rejected.headers["retry-after"]) > 0
    monkeypatch.setattr(get_settings(), "active_per_user", 3)
    monkeypatch.setattr(get_settings(), "queue_capacity", 1)
    assert http.post(f"/datasets/{second}/runs", headers=_auth(USER_B), json={}).status_code == 429
    assert http.post(f"/runs/{run}/cancel", headers=_auth(USER_B)).status_code == 200
    assert submit(0)["id"] == run


def test_atomic_window_and_restart(postgres):
    from concurrent.futures import ThreadPoolExecutor
    from app.limits import charge
    def spend(_):
        try:
            with Session(postgres) as session, session.begin():
                charge(session, "race", 3, "test")
            return True
        except AppError as exc:
            assert exc.status_code == 429
            return False
    with ThreadPoolExecutor(6) as pool:
        assert sum(pool.map(spend, range(12))) == 3
    assert not spend(0)


def test_production_ingress_limit(postgres, monkeypatch):
    monkeypatch.setattr("app.database.connection.create_db_engine", lambda settings: postgres)
    config = Settings(_env_file=None, app_env="production", ingress_per_minute=1)
    with TestClient(create_app(config)) as http:
        assert http.get("/missing").status_code == 404
        denied = http.get("/missing", headers={"X-Forwarded-For": "192.0.2.4"})
        assert denied.status_code == 429 and int(denied.headers["retry-after"]) > 0
        assert http.get("/health").status_code == 200


def test_body_and_record_limits(client, monkeypatch):
    from app.config import get_settings
    http, _ = client
    dataset = _sample_id(http)
    url = f"/datasets/{dataset}/files"
    assert http.post(url, headers=_auth(USER_B), content=iter([b"x"*550001]*2)).status_code == 413
    assert http.post(url, headers={**_auth(USER_B), "content-type": "application/json"}, content=b"{").status_code == 422
    monkeypatch.setattr(get_settings(), "records_per_day", 1)
    assert http.post(f"/workspaces/{_workspace(USER_B)}/datasets/sample", headers=_auth(USER_B),
                     json={"name": "Too many"}).status_code == 429


def test_global_budget_falls_back(client, postgres, monkeypatch):
    from app.config import get_settings
    from app.limits import charge
    http, factory = client
    dataset = _sample_id(http)
    run = http.post(f"/datasets/{dataset}/runs", headers=_auth(USER_B), json={}).json()
    monkeypatch.setattr(get_settings(), "ai_global_calls", 1)
    with Session(postgres) as session, session.begin():
        charge(session, "ai:global", 10000, "test")
    with factory() as session:
        claim = claim_next(session, "budget", run_id=uuid.UUID(run["id"]))
    class Forbidden:
        def complete(self, request):
            pytest.fail("provider should not run")
    assert execute_claimed(factory, claim, Forbidden()) == "COMPLETED_WITH_REVIEW"
    saved = http.get("/runs/" + run["id"], headers=_auth(USER_B)).json()
    assert saved["model_calls_reserved"] == 0
    assert saved["error_category"] == "budget_exhausted"


def test_file_window_at_boundary(client, monkeypatch):
    from app.config import get_settings
    http, _ = client
    headers = _auth(USER_B)
    dataset = http.post(f"/workspaces/{_workspace(USER_B)}/datasets", headers=headers, json={"name": "Bounds"}).json()["id"]
    payload = (b"record_id,amount,currency,booked_on,counterparty,reference,description,direction\n"
               b"A1,10.00,USD,2026-03-01,Synthetic,INV-1,Synthetic payment,credit\n")
    def send(content):
        return http.post(f"/datasets/{dataset}/files", headers=headers, data={"source_type": "invoice" if content != payload else "ledger"},
                         files={"file": ("ledger.csv", content, "text/csv")})
    limits = get_settings()
    monkeypatch.setattr(limits, "bytes_per_dataset", len(payload))
    assert send(payload).status_code == 200
    other = payload.replace(b"A1", b"A2")
    assert send(other).status_code == 413
    monkeypatch.setattr(limits, "bytes_per_dataset", len(payload)*2)
    monkeypatch.setattr(limits, "files_per_dataset", 1)
    assert send(other).status_code == 413
    monkeypatch.setattr(limits, "files_per_dataset", 2)
    monkeypatch.setattr(limits, "records_per_dataset", 1)
    assert send(other).status_code == 413
    monkeypatch.setattr(limits, "records_per_dataset", 2)
    assert send(other).status_code == 200
    monkeypatch.setattr(limits, "records_per_dataset", 5)
    too_big = http.post(
        f"/workspaces/{_workspace(USER_B)}/datasets/sample",
        headers=headers,
        json={"name": "Over free limit"},
    )
    assert too_big.status_code == 413
    monkeypatch.setattr(limits, "records_per_dataset", 1000)


def test_per_subject_request_windows(postgres, monkeypatch):
    from app.limits import check_request
    monkeypatch.setattr("app.database.connection.create_db_engine", lambda settings: postgres)
    config = Settings(_env_file=None, app_env="production", expensive_per_minute=1, workspaces_per_day=1)
    check_request(config, USER_A, "POST", "/datasets/id/files")
    check_request(config, USER_B, "POST", "/datasets/id/files")
    check_request(config, USER_A, "GET", "/datasets/id/runs")
    check_request(config, USER_A, "POST", "/workspaces")
    for path in ["/datasets/id/runs", "/workspaces"]:
        with pytest.raises(AppError) as caught:
            check_request(config, USER_A, "POST", path)
        assert caught.value.status_code == 429
    with Session(postgres) as session:
        assert not session.scalar(text("SELECT has_table_privilege('authenticated','workspaces','INSERT')"))
        assert not session.scalar(text("SELECT has_table_privilege('authenticated','usage_limits','SELECT')"))
        for privilege in ("TRUNCATE", "TRIGGER", "REFERENCES"):
            assert not session.scalar(text(f"SELECT has_table_privilege('service_role','usage_limits','{privilege}')"))
        assert session.scalar(text("SELECT has_table_privilege('postgres','usage_limits','INSERT')"))
        assert session.scalar(text("SELECT has_table_privilege('postgres','usage_limits','UPDATE')"))


def test_user_budget_blocks_verifier_and_large_prompt(client, monkeypatch):
    from app.config import get_settings
    from app.llm_client.errors import ProviderError
    from app.limits import charge
    http, factory = client
    dataset = _sample_id(http)
    run = http.post(f"/datasets/{dataset}/runs", headers=_auth(USER_B), json={}).json()
    settings = get_settings()
    with factory() as session, session.begin():
        charge(session, f"ai:{USER_B}", 10000, "test")
    monkeypatch.setattr(settings, "ai_user_calls", 1)
    provider = ReservingProvider(None, factory, uuid.UUID(run["id"]), 8)
    for payload in ({}, {"text": "x" * settings.ai_input_bytes}):
        with pytest.raises(ProviderError) as caught:
            provider.complete(ModelRequest("fake", "system", payload, _Tiny, 1, 16, "verifier"))
        assert caught.value.category == "budget_exhausted"


def test_phase1_zero_model_reporting_review_and_isolation(client) -> None:
    http, factory = client
    fixture = Path(__file__).resolve().parents[2] / "eval" / "datasets" / "phase1"
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets", headers=_auth(USER_A), json={"name": "SYNTHETIC Phase1 regression"})
    assert created.status_code == 200, created.text
    dataset_id = created.json()["id"]
    for source, filename in (
        ("bank_statement", "phase1_bank_statement.csv"),
        ("ledger", "phase1_ledger.csv"),
        ("invoice", "phase1_invoice.csv"),
    ):
        uploaded = http.post(
            f"/datasets/{dataset_id}/files",
            headers=_auth(USER_A),
            data={"source_type": source},
            files={"file": (filename, (fixture / filename).read_bytes(), "text/csv")},
        )
        assert uploaded.status_code == 200, uploaded.text
    started = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    assert started.status_code == 200, started.text
    session = factory()
    try:
        claim = claim_next(session, "phase1-worker", run_id=uuid.UUID(started.json()["id"]))
    finally:
        session.close()
    assert claim is not None

    class Forbidden:
        def complete(self, request):
            raise AssertionError("deterministic-only run called the provider")

    assert execute_claimed(factory, claim, Forbidden()) == "COMPLETED_WITH_REVIEW"
    run = http.get(f"/runs/{claim.run_id}", headers=_auth(USER_A)).json()
    assert run["processing_mode"] == "DETERMINISTIC_ONLY"
    assert run["model_calls_reserved"] == 0
    assert run["model_calls_completed"] == 0
    assert run["dataset_id"] == dataset_id
    assert run["workspace_id"] == _workspace(USER_A)
    decisions = http.get(f"/runs/{claim.run_id}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"]
    automatic = [item for item in decisions if item["authorization_source"] == "automatic"]
    assert sum(item["authorized_allocation_cents"] for item in automatic) == 27500
    gap = next(item for item in decisions if item["rule_id"] == "partial_or_amount_discrepancy")
    assert gap["discrepancy_cents"] == 6000
    assert gap["observed_shortfall_cents"] == 6000
    assert gap["outstanding_cents"] == 0
    assert gap["outstanding_known"] is False
    assert gap["unresolved_exposure_cents"] == 10000
    missing = next(item for item in decisions if item["rule_id"] == "missing_bank")
    assert missing["discrepancy_cents"] == 0
    assert missing["missing_evidence_cents"] == 2200
    assert missing["unresolved_exposure_cents"] == 2200
    reviews = http.get(f"/runs/{claim.run_id}/reviews", headers=_auth(USER_A)).json()["items"]
    missing_review = next(item for item in reviews if item["reason_code"] == "missing_bank")
    assert "needs_review" != missing_review["reason_code"]
    assert "not a confirmed financial loss" in missing_review["explanation"]
    assert "22.00 USD" in missing_review["explanation"]
    gap_review = next(item for item in reviews if "60.00 USD" in item["explanation"])
    assert gap_review["discrepancy_cents"] == 6000
    events = http.get(f"/runs/{claim.run_id}/events", headers=_auth(USER_A), params={"after": 0, "page_size": 100}).json()["items"]
    kinds = [item["event_type"] for item in events]
    assert "model_skipped" in kinds
    assert "model_request_failed" not in kinds
    assert "provider_not_configured" not in kinds
    summary = http.get(f"/workspaces/{_workspace(USER_A)}/summary", headers=_auth(USER_A)).json()
    assert summary["discrepancy_cents"] >= 6000
    assert summary["unresolved_exposure_cents"] >= 18500
    assert summary["amounts_available"] is True
    assert summary["outstanding_known"] is False
    assert all(item["outstanding_cents"] == 0 for item in decisions)
    hidden = http.get(f"/runs/{claim.run_id}/decisions", headers=_auth(USER_B))
    assert hidden.status_code == 404
    review_id = gap_review["id"]
    omitted = http.post(
        f"/reviews/{review_id}/decision",
        headers=_auth(USER_A),
        json={"comment": "A reviewer must choose an action first."},
    )
    assert omitted.status_code == 422
    rejected_approval = http.post(
        f"/reviews/{review_id}/decision",
        headers=_auth(USER_A),
        json={
            "action": "approve",
            "comment": "Trying to approve without a valid allocation.",
            "allocation_record_ids": gap["record_ids"],
            "allocation_invoice_ids": [gap["record_ids"][-1]] * len(gap["record_ids"]),
            "allocation_amounts": [10000] * len(gap["record_ids"]),
        },
    )
    assert rejected_approval.status_code == 422
    assert rejected_approval.json()["code"] == "integrity_rejected"
    still_open = http.get(f"/reviews/{review_id}", headers=_auth(USER_A)).json()
    assert still_open["status"] == "OPEN"


def _upload_phase1(http, name: str) -> str:
    fixture = Path(__file__).resolve().parents[2] / "eval" / "datasets" / "phase1"
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets", headers=_auth(USER_A), json={"name": name})
    assert created.status_code == 200, created.text
    dataset_id = created.json()["id"]
    for source, filename in (
        ("bank_statement", "phase1_bank_statement.csv"),
        ("ledger", "phase1_ledger.csv"),
        ("invoice", "phase1_invoice.csv"),
    ):
        uploaded = http.post(
            f"/datasets/{dataset_id}/files",
            headers=_auth(USER_A),
            data={"source_type": source},
            files={"file": (filename, (fixture / filename).read_bytes(), "text/csv")},
        )
        assert uploaded.status_code == 200, uploaded.text
    return dataset_id


def _finish_run(http, factory, dataset_id: str, worker: str) -> uuid.UUID:
    started = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    assert started.status_code == 200, started.text
    session = factory()
    try:
        claim = claim_next(session, worker, run_id=uuid.UUID(started.json()["id"]))
    finally:
        session.close()
    assert claim is not None

    class Forbidden:
        def complete(self, request):
            raise AssertionError("deterministic-only run called the provider")

    assert execute_claimed(factory, claim, Forbidden()) in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    return claim.run_id


def _summary(http) -> dict:
    payload = http.get(f"/workspaces/{_workspace(USER_A)}/summary", headers=_auth(USER_A))
    assert payload.status_code == 200, payload.text
    return payload.json()


def test_repeated_runs_do_not_double_count_current_balances(client) -> None:
    http, factory = client
    dataset_id = _upload_phase1(http, "SYNTHETIC Phase1 rerun")
    first = _finish_run(http, factory, dataset_id, "phase1-rerun-a")
    first_notice = http.get(f"/datasets/{dataset_id}/run-notice", headers=_auth(USER_A))
    assert first_notice.status_code == 200
    assert first_notice.json()["requires_fresh_reconciliation_confirmation"] is False
    after_first = _summary(http)
    first_decisions = http.get(f"/runs/{first}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"]
    first_gap = next(item for item in first_decisions if item["rule_id"] == "partial_or_amount_discrepancy")
    assert first_gap["discrepancy_cents"] == 6000
    queued = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    assert queued.status_code == 200, queued.text
    during = _summary(http)
    assert during["discrepancy_cents"] == after_first["discrepancy_cents"]
    assert during["unresolved_exposure_cents"] == after_first["unresolved_exposure_cents"]
    assert during["authorized_automatic"] == after_first["authorized_automatic"]
    assert during["pending_reviews"] == after_first["pending_reviews"]
    cancelled = http.post(f"/runs/{queued.json()['id']}/cancel", headers=_auth(USER_A))
    assert cancelled.status_code == 200, cancelled.text
    after_cancel = _summary(http)
    assert after_cancel["discrepancy_cents"] == after_first["discrepancy_cents"]
    assert after_cancel["run_count"] == after_first["run_count"] + 1
    second = _finish_run(http, factory, dataset_id, "phase1-rerun-b")
    after_second = _summary(http)
    assert after_second["discrepancy_cents"] == after_first["discrepancy_cents"]
    assert after_second["observed_shortfall_cents"] == after_first["observed_shortfall_cents"]
    assert after_second["unresolved_exposure_cents"] == after_first["unresolved_exposure_cents"]
    assert after_second["authorized_automatic"] == after_first["authorized_automatic"]
    assert after_second["authorized_allocation_cents"] == after_first["authorized_allocation_cents"]
    assert after_second["pending_reviews"] == after_first["pending_reviews"]
    assert after_second["unmatched_records"] == after_first["unmatched_records"]
    first_open = http.get(f"/runs/{first}/reviews", headers=_auth(USER_A), params={"status": "OPEN"}).json()["items"]
    assert len(first_open) == 4
    assert after_second["historical_open_reviews"] >= after_cancel["historical_open_reviews"] + 4
    assert after_second["run_count"] == after_cancel["run_count"] + 1
    historical = http.get(f"/runs/{first}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"]
    historical_gap = next(item for item in historical if item["rule_id"] == "partial_or_amount_discrepancy")
    assert historical_gap["discrepancy_cents"] == 6000
    current = http.get(f"/runs/{second}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"]
    assert sum(item["authorized_allocation_cents"] for item in current if item["authorization_source"] == "automatic") == 27500
    failed = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    assert failed.status_code == 200, failed.text
    session = factory()
    try:
        claim = claim_next(session, "phase1-rerun-fail", run_id=uuid.UUID(failed.json()["id"]))
    finally:
        session.close()
    assert claim is not None
    session = factory()
    try:
        assert mark_failed(session, claim, "worker_error") is True
    finally:
        session.close()
    after_fail = _summary(http)
    assert after_fail["discrepancy_cents"] == after_second["discrepancy_cents"]
    assert after_fail["unresolved_exposure_cents"] == after_second["unresolved_exposure_cents"]
    assert after_fail["pending_reviews"] == after_second["pending_reviews"]
    assert after_fail["run_count"] == after_second["run_count"] + 1


def test_independent_and_overlapping_datasets_are_not_collapsed(client) -> None:
    http, factory = client
    before = _summary(http)
    first = _upload_phase1(http, "SYNTHETIC overlap A")
    _finish_run(http, factory, first, "phase1-overlap-a")
    after_first = _summary(http)
    first_discrepancy = after_first["discrepancy_cents"] - before["discrepancy_cents"]
    first_exposure = after_first["unresolved_exposure_cents"] - before["unresolved_exposure_cents"]
    first_unmatched = after_first["unmatched_records"] - before["unmatched_records"]
    first_allocation = after_first["authorized_allocation_cents"] - (before["authorized_allocation_cents"] or 0)
    assert first_discrepancy == 6000
    assert first_exposure == 18500
    assert first_allocation == 27500
    assert first_unmatched > 0
    second = _upload_phase1(http, "SYNTHETIC overlap B")
    after_upload = _summary(http)
    assert after_upload["unmatched_records"] - after_first["unmatched_records"] == 28
    _finish_run(http, factory, second, "phase1-overlap-b")
    after_second = _summary(http)
    assert after_second["discrepancy_cents"] - after_first["discrepancy_cents"] == 6000
    assert after_second["unresolved_exposure_cents"] - after_first["unresolved_exposure_cents"] == 18500
    assert after_second["authorized_allocation_cents"] - after_first["authorized_allocation_cents"] == 27500
    assert after_second["unmatched_records"] - after_first["unmatched_records"] == first_unmatched
    left = _upload_exact(http, "SYNTHETIC independent left", "left")
    right = _upload_exact(http, "SYNTHETIC independent right", "right")
    _finish_run(http, factory, left, "phase1-independent-left")
    mid = _summary(http)
    _finish_run(http, factory, right, "phase1-independent-right")
    after_independent = _summary(http)
    assert after_independent["authorized_allocation_cents"] - mid["authorized_allocation_cents"] == 4100
    assert after_independent["authorized_automatic"] - mid["authorized_automatic"] == 1


def test_review_lifecycle_supersession_and_isolation(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Lifecycle A"})
    assert created.status_code == 200, created.text
    dataset_a = created.json()["id"]
    first = _finish_sample(http, factory, dataset_a, "lifecycle-a1")
    review = http.get(f"/runs/{first}/reviews", headers=_auth(USER_A)).json()["items"][0]
    assert review["actionable"] is True
    assert review["superseded"] is False
    current_queue = http.get(f"/workspaces/{_workspace(USER_A)}/reviews", headers=_auth(USER_A), params={"status": "OPEN", "scope": "current"}).json()
    summary = http.get(f"/workspaces/{_workspace(USER_A)}/summary", headers=_auth(USER_A)).json()
    assert current_queue["total"] == summary["pending_reviews"]
    queued = http.post(f"/datasets/{dataset_a}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    assert queued.status_code == 200, queued.text
    still_open = http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()
    assert still_open["actionable"] is True
    cancelled = http.post(f"/runs/{queued.json()['id']}/cancel", headers=_auth(USER_A))
    assert cancelled.status_code == 200
    assert http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()["actionable"] is True
    failed = http.post(f"/datasets/{dataset_a}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    session = factory()
    try:
        claim = claim_next(session, "lifecycle-fail", run_id=uuid.UUID(failed.json()["id"]))
    finally:
        session.close()
    assert claim is not None
    session = factory()
    try:
        assert mark_failed(session, claim, "worker_error") is True
    finally:
        session.close()
    assert http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()["actionable"] is True
    other = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Lifecycle B"})
    dataset_b = other.json()["id"]
    run_b = _finish_sample(http, factory, dataset_b, "lifecycle-b1")
    review_b = http.get(f"/runs/{run_b}/reviews", headers=_auth(USER_A)).json()["items"][0]
    second = _finish_sample(http, factory, dataset_a, "lifecycle-a2")
    superseded = http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()
    assert superseded["status"] == "OPEN"
    assert superseded["superseded"] is True
    assert superseded["actionable"] is False
    assert "read-only" in (superseded["superseded_reason"] or "") or "earlier reconciliation run" in (superseded["superseded_reason"] or "")
    historical = http.get(f"/workspaces/{_workspace(USER_A)}/reviews", headers=_auth(USER_A), params={"scope": "superseded"}).json()
    assert any(item["id"] == review["id"] for item in historical["items"])
    current = http.get(f"/workspaces/{_workspace(USER_A)}/reviews", headers=_auth(USER_A), params={"status": "OPEN", "scope": "current"}).json()
    assert all(item["id"] != review["id"] for item in current["items"])
    assert any(item["run_id"] == str(second) for item in current["items"])
    blocked = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_A),
        json={"action": "reject", "comment": "A superseded review must stay read-only."},
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "conflict"
    assert "superseded" in blocked.json()["message"]
    still_historical = http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()
    assert still_historical["status"] == "OPEN"
    hidden = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_B),
        json={"action": "reject", "comment": "Cross-account decision must be blocked."},
    )
    assert hidden.status_code == 404
    assert http.get(f"/reviews/{review_b['id']}", headers=_auth(USER_A)).json()["actionable"] is True
    invalid = http.post(
        f"/reviews/{review_b['id']}/decision",
        headers=_auth(USER_A),
        json={
            "action": "approve",
            "comment": "This amount is intentionally too large.",
            "allocation_record_ids": ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
            "allocation_invoice_ids": ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
            "allocation_amounts": [999999, 999999, 999999],
        },
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "integrity_rejected"
    current_review = next(item for item in current["items"] if item["run_id"] == str(second))
    approved = http.post(
        f"/reviews/{current_review['id']}/decision",
        headers=_auth(USER_A),
        json={
            "action": "approve",
            "comment": "Supplier confirmed this partial payment.",
            "allocation_record_ids": ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
            "allocation_invoice_ids": ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
            "allocation_amounts": [4000, 4000, 4000],
        },
    )
    assert approved.status_code == 200, approved.text
    old_decision = http.get(f"/runs/{first}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"]
    gap = next(item for item in old_decision if "demo-invoice-200" in item["record_ids"])
    assert gap["human_authorized"] is False
    assert http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()["status"] == "OPEN"


def test_human_authorization_is_not_copied_onto_a_later_run(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Human rerun"})
    dataset_id = created.json()["id"]
    first = _finish_sample(http, factory, dataset_id, "human-rerun-a")
    review = http.get(f"/runs/{first}/reviews", headers=_auth(USER_A)).json()["items"][0]
    approved = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_A),
        json={
            "action": "approve",
            "comment": "Supplier confirmed this partial payment.",
            "allocation_record_ids": ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
            "allocation_invoice_ids": ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
            "allocation_amounts": [4000, 4000, 4000],
        },
    )
    assert approved.status_code == 200, approved.text
    first_gap = next(item for item in http.get(f"/runs/{first}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"] if item["human_authorized"])
    blocked = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "conflict"
    notice = http.get(f"/datasets/{dataset_id}/run-notice", headers=_auth(USER_A))
    assert notice.status_code == 200
    assert notice.json()["requires_fresh_reconciliation_confirmation"] is True
    assert notice.json()["human_authorized_decisions"] >= 1
    assert "Previous authorizations are not automatically carried forward." in notice.json()["notices"]
    assert http.get(f"/datasets/{dataset_id}/run-notice", headers=_auth(USER_B)).status_code == 404
    started = http.post(
        f"/datasets/{dataset_id}/runs",
        headers=_auth(USER_A),
        json={"model_call_limit": 0, "confirm_fresh_reconciliation": True},
    )
    assert started.status_code == 200, started.text
    session = factory()
    try:
        claim = claim_next(session, "human-rerun-b", run_id=uuid.UUID(started.json()["id"]))
    finally:
        session.close()
    assert claim is not None

    class Forbidden:
        def complete(self, request):
            raise AssertionError("deterministic-only run called the provider")

    assert execute_claimed(factory, claim, Forbidden()) in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    second = claim.run_id
    historical = next(item for item in http.get(f"/runs/{first}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"] if item["id"] == first_gap["id"])
    assert historical["human_authorized"] is True
    assert historical["authorization_source"] == "human"
    assert historical["authorized_allocation_cents"] == 4000
    stored_review = http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()
    assert stored_review["decision_comment"] == "Supplier confirmed this partial payment."
    assert stored_review["status"] == "APPROVED"
    historical_reviews = http.get(
        f"/workspaces/{_workspace(USER_A)}/reviews",
        headers=_auth(USER_A),
        params={"scope": "superseded"},
    ).json()["items"]
    historical_review = next(item for item in historical_reviews if item["id"] == review["id"])
    assert historical_review["decision_comment"] == "Supplier confirmed this partial payment."
    assert historical_review["decision_action"] == "approve"
    assert historical_review["decided_at"]
    assert historical_review["superseded"] is True
    assert http.get(
        f"/workspaces/{_workspace(USER_A)}/reviews",
        headers=_auth(USER_B),
        params={"scope": "superseded"},
    ).status_code == 404
    later = http.get(f"/runs/{second}/decisions", headers=_auth(USER_A), params={"page_size": 50}).json()["items"]
    later_gap = next(item for item in later if "demo-invoice-200" in item["record_ids"])
    assert later_gap["human_authorized"] is False
    assert later_gap["authorization_source"] != "human"
    later_reviews = http.get(f"/runs/{second}/reviews", headers=_auth(USER_A), params={"status": "OPEN"}).json()["items"]
    assert later_reviews
    assert http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()["status"] == "APPROVED"


def test_concurrent_review_and_run_completion(client) -> None:
    http, factory = client
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets/sample", headers=_auth(USER_A), json={"name": "Lifecycle race"})
    dataset_id = created.json()["id"]
    first = _finish_sample(http, factory, dataset_id, "lifecycle-race-a")
    review = http.get(f"/runs/{first}/reviews", headers=_auth(USER_A)).json()["items"][0]
    started = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    session = factory()
    try:
        claim = claim_next(session, "lifecycle-race-b", run_id=uuid.UUID(started.json()["id"]))
    finally:
        session.close()
    assert claim is not None
    barrier = threading.Barrier(2)
    results: list[tuple[str, int | str]] = []

    def submit() -> None:
        from app.finance.review_flow import decide_review

        local = factory()
        try:
            barrier.wait()
            decide_review(local, USER_A, uuid.UUID(review["id"]), "reject", "Reviewing the current run before a later completion.", None)
            local.commit()
            results.append(("review", 200))
        except AppError as exc:
            local.rollback()
            results.append(("review", exc.status_code))
        finally:
            local.close()

    def complete() -> None:
        barrier.wait()
        results.append(("run", execute_claimed(factory, claim)))

    threads = [threading.Thread(target=submit), threading.Thread(target=complete)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    review_result = next(item[1] for item in results if item[0] == "review")
    run_result = next(item[1] for item in results if item[0] == "run")
    assert run_result in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    saved = http.get(f"/reviews/{review['id']}", headers=_auth(USER_A)).json()
    if review_result == 200:
        assert saved["status"] == "REJECTED"
    else:
        assert review_result == 409
        assert saved["status"] == "OPEN"
        assert saved["superseded"] is True
    blocked = http.post(
        f"/reviews/{review['id']}/decision",
        headers=_auth(USER_A),
        json={"action": "unresolved", "comment": "A finished race must not authorize a superseded review."},
    )
    if saved["status"] == "OPEN":
        assert blocked.status_code == 409
    else:
        assert blocked.status_code == 409


def _finish_sample(http, factory, dataset_id: str, worker: str) -> uuid.UUID:
    started = http.post(f"/datasets/{dataset_id}/runs", headers=_auth(USER_A), json={"model_call_limit": 0})
    assert started.status_code == 200, started.text
    session = factory()
    try:
        claim = claim_next(session, worker, run_id=uuid.UUID(started.json()["id"]))
    finally:
        session.close()
    assert claim is not None

    class Forbidden:
        def complete(self, request):
            raise AssertionError("deterministic-only run called the provider")

    assert execute_claimed(factory, claim, Forbidden()) in {"COMPLETED", "COMPLETED_WITH_REVIEW"}
    return claim.run_id


def _upload_exact(http, name: str, suffix: str) -> str:
    created = http.post(f"/workspaces/{_workspace(USER_A)}/datasets", headers=_auth(USER_A), json={"name": name})
    assert created.status_code == 200, created.text
    dataset_id = created.json()["id"]
    header = "record_id,amount,currency,booked_on,counterparty,reference,description,direction,account_id\n"
    rows = {
        "bank_statement": f"{suffix}-bank,41.00,USD,2026-03-18,Independent {suffix},INV-{suffix},SYNTHETIC independent exact,debit,SYN-IND\n",
        "ledger": f"{suffix}-ledger,41.00,USD,2026-03-18,Independent {suffix},INV-{suffix},SYNTHETIC independent exact,credit,\n",
        "invoice": f"{suffix}-invoice,41.00,USD,2026-03-18,Independent {suffix},INV-{suffix},SYNTHETIC independent exact,credit,\n",
    }
    for source, body in rows.items():
        uploaded = http.post(
            f"/datasets/{dataset_id}/files",
            headers=_auth(USER_A),
            data={"source_type": source},
            files={"file": (f"{suffix}-{source}.csv", (header + body).encode(), "text/csv")},
        )
        assert uploaded.status_code == 200, uploaded.text
    return dataset_id


def test_inr_workspace_keeps_native_amounts_and_rejects_usd(client, postgres) -> None:
    http, factory = client
    workspace_id = uuid.UUID("00000000-0000-4000-8000-00000000c1a1")
    with postgres.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO workspaces (id, owner_id, name, currency) VALUES (:id, :owner, 'India books', 'INR')"
            ),
            {"id": workspace_id, "owner": USER_A},
        )
    created = http.post(f"/workspaces/{workspace_id}/datasets", headers=_auth(USER_A), json={"name": "INR books"})
    assert created.status_code == 200, created.text
    assert created.json()["currency"] == "INR"
    dataset_id = created.json()["id"]
    header = "record_id,amount,currency,booked_on,counterparty,reference,description,direction,account_id\n"
    files = {
        "bank_statement": "inr-bank,1250000.50,INR,2026-03-01,Northwind Supplies,INV-INR,Supplier payment,debit,SYN-INR\n",
        "ledger": "inr-ledger,1250000.50,INR,2026-03-01,Northwind Supplies,INV-INR,Supplier payment,credit,\n",
        "invoice": "inr-invoice,1250000.50,INR,2026-03-01,Northwind Supplies,INV-INR,Supplier invoice,credit,\n",
    }
    for source, body in files.items():
        uploaded = http.post(
            f"/datasets/{dataset_id}/files",
            headers=_auth(USER_A),
            data={"source_type": source},
            files={"file": (f"{source}.csv", (header + body).encode(), "text/csv")},
        )
        assert uploaded.status_code == 200, uploaded.text
    mismatch = http.post(
        f"/workspaces/{workspace_id}/datasets",
        headers=_auth(USER_A),
        json={"name": "Mismatch"},
    )
    rejected = http.post(
        f"/datasets/{mismatch.json()['id']}/files",
        headers=_auth(USER_A),
        data={"source_type": "bank_statement"},
        files={"file": ("usd.csv", (header + "usd-bank,50.00,USD,2026-03-01,Northwind Supplies,INV-USD,Supplier payment,debit,SYN-INR\n").encode(), "text/csv")},
    )
    assert rejected.status_code == 422
    assert http.get(f"/datasets/{dataset_id}", headers=_auth(USER_B)).status_code == 404
    run_id = _finish_sample(http, factory, dataset_id, "inr-worker")
    records = http.get(f"/datasets/{dataset_id}/records", headers=_auth(USER_A)).json()["items"]
    assert {item["currency"] for item in records} == {"INR"}
    assert {item["amount_cents"] for item in records} == {125000050}
    decisions = http.get(f"/runs/{run_id}/decisions", headers=_auth(USER_A)).json()["items"]
    assert any(item["auto_resolved"] and item["currency"] == "INR" for item in decisions)
    summary = http.get(f"/workspaces/{workspace_id}/summary", headers=_auth(USER_A)).json()
    assert summary["currency"] == "INR"
    assert summary["amounts_available"] is True
    assert summary["authorized_allocation_cents"] == 125000050


def test_mixed_workspace_totals_are_unavailable(client, postgres) -> None:
    http, factory = client
    workspace_id = uuid.UUID("00000000-0000-4000-8000-00000000c1a2")
    with postgres.begin() as conn:
        conn.execute(
            text("INSERT INTO workspaces (id, owner_id, name, currency) VALUES (:id, :owner, 'Mixed books', 'INR')"),
            {"id": workspace_id, "owner": USER_A},
        )
    inr = http.post(f"/workspaces/{workspace_id}/datasets", headers=_auth(USER_A), json={"name": "INR native"})
    usd = http.post(f"/workspaces/{workspace_id}/datasets", headers=_auth(USER_A), json={"name": "USD legacy"})
    assert inr.status_code == 200 and usd.status_code == 200
    with postgres.begin() as conn:
        conn.execute(text("UPDATE financial_datasets SET currency = 'USD' WHERE id = :id"), {"id": usd.json()["id"]})
    header = "record_id,amount,currency,booked_on,counterparty,reference,description,direction,account_id\n"
    for dataset_id, currency, prefix in ((inr.json()["id"], "INR", "mix-inr"), (usd.json()["id"], "USD", "mix-usd")):
        files = {
            "bank_statement": f"{prefix}-bank,50.00,{currency},2026-03-01,Northwind Supplies,INV-{prefix},Supplier payment,debit,SYN-MIX\n",
            "ledger": f"{prefix}-ledger,50.00,{currency},2026-03-01,Northwind Supplies,INV-{prefix},Supplier payment,credit,\n",
            "invoice": f"{prefix}-invoice,50.00,{currency},2026-03-01,Northwind Supplies,INV-{prefix},Supplier invoice,credit,\n",
        }
        for source, body in files.items():
            uploaded = http.post(
                f"/datasets/{dataset_id}/files",
                headers=_auth(USER_A),
                data={"source_type": source},
                files={"file": (f"{source}.csv", (header + body).encode(), "text/csv")},
            )
            assert uploaded.status_code == 200, uploaded.text
        _finish_sample(http, factory, dataset_id, prefix)
    mixed = http.get(f"/workspaces/{workspace_id}/summary", headers=_auth(USER_A)).json()
    assert mixed["amounts_available"] is False
    assert mixed["currency"] == "MIXED"
    assert mixed["authorized_allocation_cents"] is None
    assert mixed["outstanding_cents"] is None


@pytest.mark.parametrize("code", ["USD", "INR", "EUR", "GBP", "AED", "SGD", "CAD", "AUD"])
def test_each_supported_currency_is_stored_without_conversion(client, postgres, code: str) -> None:
    http, _factory = client
    workspace_id = uuid.uuid4()
    with postgres.begin() as conn:
        conn.execute(
            text("INSERT INTO workspaces (id, owner_id, name, currency) VALUES (:id, :owner, :name, :currency)"),
            {"id": workspace_id, "owner": USER_A, "name": f"{code} books", "currency": code},
        )
    created = http.post(f"/workspaces/{workspace_id}/datasets", headers=_auth(USER_A), json={"name": f"{code} dataset"})
    assert created.status_code == 200, created.text
    assert created.json()["currency"] == code
    dataset_id = created.json()["id"]
    header = "record_id,amount,booked_on,counterparty,reference,description,direction,account_id\n"
    uploaded = http.post(
        f"/datasets/{dataset_id}/files",
        headers=_auth(USER_A),
        data={"source_type": "bank_statement"},
        files={"file": ("bank.csv", (header + f"{code.lower()}-bank,1250000.50,2026-03-01,Northwind Supplies,INV-{code},Supplier payment,debit,SYN-{code}\n").encode(), "text/csv")},
    )
    assert uploaded.status_code == 200, uploaded.text
    records = http.get(f"/datasets/{dataset_id}/records", headers=_auth(USER_A)).json()["items"]
    assert records[0]["currency"] == code
    assert records[0]["amount_cents"] == 125000050
    rejected = http.post(
        f"/datasets/{dataset_id}/files",
        headers=_auth(USER_A),
        data={"source_type": "ledger"},
        files={"file": ("ledger.csv", b"record_id,amount,currency,booked_on,counterparty,reference,description,direction\n"
                        + f"{code.lower()}-ledger,10.00,JPY,2026-03-01,Northwind Supplies,INV-{code},Supplier payment,credit\n".encode(), "text/csv")},
    )
    assert rejected.status_code == 422
