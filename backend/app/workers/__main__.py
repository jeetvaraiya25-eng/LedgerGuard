"""Process queued reconciliation jobs.

Start from the backend directory:

    .venv/bin/python -m app.workers --once
    .venv/bin/python -m app.workers

Live Gemini calls stay off unless LEDGERGUARD_LIVE_GEMINI=1 is set in the
environment. The default worker uses the local controlled provider.
"""

import argparse
import os
import signal
from threading import Event
import uuid

from app.config import Settings, get_settings
from app.database.connection import create_db_engine
from app.finance.execute import execute_claimed, session_factory_for
from app.finance.jobs import claim_next


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LedgerGuard reconciliation worker")
    parser.add_argument("--once", action="store_true", help="Claim and finish at most one job.")
    parser.add_argument("--worker-id", default="")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    args = parser.parse_args(argv)
    settings = get_settings()
    provider = _provider(settings)
    engine = create_db_engine(settings)
    factory = session_factory_for(engine)
    worker_id = args.worker_id or f"worker-{uuid.uuid4().hex[:8]}"
    stopping = Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopping.set())
    while not stopping.is_set():
        session = factory()
        try:
            claim = claim_next(session, worker_id)
        finally:
            session.close()
        if claim is None:
            if args.once:
                return 0
            stopping.wait(max(0.2, args.poll_seconds))
            continue
        execute_claimed(factory, claim, provider, settings=settings)
        if args.once:
            return 0
    return 0


def _provider(settings: Settings):
    if os.environ.get("LEDGERGUARD_LIVE_GEMINI") != "1":
        if settings.app_env.strip().lower() == "production":
            raise RuntimeError("Production workers require LEDGERGUARD_LIVE_GEMINI=1.")
        return None
    if not settings.is_configured(settings.gemini_api_key):
        raise RuntimeError("Live Gemini requires GEMINI_API_KEY.")
    from app.llm_client.gemini import GeminiProvider

    return GeminiProvider(settings)


if __name__ == "__main__":
    raise SystemExit(main())
