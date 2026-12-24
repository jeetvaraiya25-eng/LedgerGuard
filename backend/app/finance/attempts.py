"""Reserve a model attempt in a committed transaction before the provider is called."""

import logging
import json
from app.config import get_settings
from app.limits import charge
from app.exceptions import AppError
import uuid
from collections.abc import Callable
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.finance import ModelAttempt, ReconciliationRun
from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelRequest, ModelResponse


class ReservingProvider:
    """Persist the attempt, commit it, then call the inner provider.

    A crash after the commit leaves the attempt RESERVED. That reservation
    still counts against the run budget. This is not exactly-once delivery.
    """

    def __init__(self, inner: object, session_factory: Callable[[], Session], run_id: uuid.UUID, limit: int) -> None:
        self.inner = inner
        self.session_factory = session_factory
        self.run_id = run_id
        self.limit = limit
        self.sequence = 0

    def complete(self, request: ModelRequest) -> ModelResponse:
        size = sum(len(part.encode("utf-8")) for part in (
            request.system_instruction, json.dumps({"untrusted_payload": request.payload}, sort_keys=True),
            json.dumps(request.schema.model_json_schema())))
        if size > get_settings().ai_input_bytes:
            raise ProviderError("budget_exhausted")
        self.sequence += 1
        key = f"req-{self.run_id}-{request.agent}-{self.sequence}-{uuid.uuid4().hex[:8]}"
        self._reserve(key, request.agent)
        try:
            response = self.inner.complete(request)
        except ProviderError as exc:
            self._finish(key, "FAILED", exc.category, 0, 0)
            raise
        except Exception:
            self._finish(key, "FAILED", "unexpected", 0, 0)
            raise
        usage = response.usage
        self._finish(
            key,
            "COMPLETED",
            None,
            usage.input_tokens or 0,
            usage.output_tokens or 0,
        )
        return response

    def _reserve(self, key: str, agent: str) -> None:
        session = self.session_factory()
        try:
            run = session.scalar(select(ReconciliationRun).where(ReconciliationRun.id == self.run_id).with_for_update())
            if run is None:
                raise ProviderError("missing_configuration")
            used = session.scalar(select(func.count()).select_from(ModelAttempt).where(ModelAttempt.run_id == self.run_id)) or 0
            settings = get_settings()
            try:
                for scope, cap in ((f"ai:{run.initiated_by}", settings.ai_user_calls),
                                   ("ai:global", settings.ai_global_calls)):
                    charge(session, scope, cap, "AI budget exhausted.", seconds=settings.ai_window_seconds)
            except AppError:
                raise ProviderError("budget_exhausted") from None
            if int(used) >= min(run.model_calls_limit, self.limit, settings.max_model_calls):
                raise ProviderError("budget_exhausted")
            session.add(
                ModelAttempt(
                    run_id=run.id,
                    workspace_id=run.workspace_id,
                    attempt_key=key,
                    agent=agent,
                    status="RESERVED",
                )
            )
            run.model_calls_reserved = int(used) + 1
            session.commit()
        except ProviderError:
            session.rollback()
            raise
        except Exception as exc:
            session.rollback()
            logger.warning("Model attempt reservation failed type=%s", type(exc).__name__)
            raise ProviderError("unexpected") from None
        finally:
            session.close()

    def _finish(self, key: str, status: str, category: str | None, input_tokens: int, output_tokens: int) -> None:
        session = self.session_factory()
        try:
            attempt = session.scalar(
                select(ModelAttempt).where(ModelAttempt.run_id == self.run_id, ModelAttempt.attempt_key == key)
            )
            if attempt is None or attempt.status != "RESERVED":
                return
            attempt.status = status
            attempt.error_category = category
            attempt.input_tokens = input_tokens
            attempt.output_tokens = output_tokens
            attempt.completed_at = datetime.now(timezone.utc)
            if status == "COMPLETED":
                run = session.get(ReconciliationRun, self.run_id)
                if run is not None:
                    run.model_calls_completed += 1
                    run.input_tokens += input_tokens
                    run.output_tokens += output_tokens
            session.commit()
        except Exception:
            session.rollback()
        finally:
            session.close()
