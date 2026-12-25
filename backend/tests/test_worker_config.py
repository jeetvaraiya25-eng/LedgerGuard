import pytest

from app.config import Settings
from app.workers.__main__ import _provider


def test_production_worker_requires_live_provider(monkeypatch):
    monkeypatch.delenv("LEDGERGUARD_LIVE_GEMINI", raising=False)
    with pytest.raises(RuntimeError, match="LEDGERGUARD_LIVE_GEMINI"):
        _provider(Settings(_env_file=None, app_env="production"))


def test_explicit_live_provider_requires_key(monkeypatch):
    monkeypatch.setenv("LEDGERGUARD_LIVE_GEMINI", "1")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        _provider(Settings(_env_file=None, gemini_api_key=None))


def test_development_worker_allows_controlled_provider(monkeypatch):
    monkeypatch.delenv("LEDGERGUARD_LIVE_GEMINI", raising=False)
    assert _provider(Settings(_env_file=None, app_env="development")) is None


def test_termination_drains_current_claim(monkeypatch):
    import signal
    from unittest.mock import Mock
    from app.workers import __main__ as worker

    handlers = {}
    monkeypatch.setattr(worker.signal, "signal", lambda sig, fn: handlers.update({sig: fn}))
    monkeypatch.setattr(worker, "get_settings", lambda: Settings(_env_file=None, app_env="test"))
    monkeypatch.setattr(worker, "create_db_engine", Mock())
    monkeypatch.setattr(worker, "session_factory_for", Mock())
    monkeypatch.delenv("LEDGERGUARD_LIVE_GEMINI", raising=False)
    claim = Mock(side_effect=[object(), AssertionError("claimed after termination")])
    from app.workers import runtime

    monkeypatch.setattr(runtime, "claim_next", claim)
    finished = []

    def execute(*args, **kwargs):
        handlers[signal.SIGTERM](None, None)
        finished.append(True)

    monkeypatch.setattr(runtime, "execute_claimed", execute)
    assert worker.main([]) == 0
    assert finished == [True] and claim.call_count == 1
