"""Primary, same-provider model failover, and an optional second provider.

Switching Gemini models does not protect against a Gemini outage. That path uses
the secondary provider when one is configured. Otherwise the run falls back to
deterministic decisions.
"""

import random
from dataclasses import replace

from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelRequest, ModelResponse
from app.resilience.circuit import CircuitBreaker
from app.resilience.classify import as_provider_error, is_retryable
from app.resilience.events import resilience_event
from app.resilience.retry import backoff_delay


class ProviderRouter:
    def __init__(self, primary: object, session: object, secondary: object | None = None, fallback_model: str = "") -> None:
        self.primary = primary
        self.secondary = secondary
        self.fallback_model = fallback_model
        self.session = session
        self.primary_breaker = CircuitBreaker("primary", session.breaker_threshold, session.breaker_cooldown, session.clock)
        self.secondary_breaker = CircuitBreaker("secondary", session.breaker_threshold, session.breaker_cooldown, session.clock)
        self._rng = random.Random(session.rng_seed)
        self._last = "unavailable"

    def complete(self, request: ModelRequest) -> ModelResponse:
        started = self.session.clock.now()
        self._emit(request, "provider_request_started", attempt=1, provider="primary")
        response = self._target(
            "primary",
            self.primary,
            self.primary_breaker,
            request,
            request.model,
            started,
            first_free=self.session.precharged,
        )
        if response is not None:
            return response
        if self._last == "budget_exhausted":
            raise ProviderError("budget_exhausted")
        if (
            self.primary_breaker.state != "OPEN"
            and self._last == "invalid_model"
            and self.fallback_model
            and self.fallback_model != request.model
        ):
            self.session.failovers += 1
            self.session.mode = "FALLBACK_MODEL"
            self._emit(request, "provider_switched", provider="primary", model=self.fallback_model, reason="fallback_model")
            response = self._target(
                "primary",
                self.primary,
                self.primary_breaker,
                request,
                self.fallback_model,
                started,
                first_free=False,
            )
            if response is not None:
                return response
            if self._last == "budget_exhausted":
                raise ProviderError("budget_exhausted")
        if self.secondary is not None:
            self.session.failovers += 1
            self.session.mode = "SECONDARY_PROVIDER"
            model = self.session.secondary_model or request.model
            self._emit(request, "provider_switched", provider="secondary", model=model, reason="secondary_provider")
            response = self._target(
                "secondary",
                self.secondary,
                self.secondary_breaker,
                request,
                model,
                started,
                first_free=False,
            )
            if response is not None:
                return response
        else:
            self.session.avoided += 1
            self._emit(request, "secondary_provider_unavailable", provider="secondary", reason="not_configured")
        if self._last == "budget_exhausted":
            raise ProviderError("budget_exhausted")
        self.session.mode = "DETERMINISTIC_ONLY"
        self._emit(request, "deterministic_fallback_activated", provider="primary", reason=self._last)
        raise ProviderError(self._last or "unavailable")

    def _target(
        self,
        provider_name: str,
        provider: object,
        breaker: CircuitBreaker,
        request: ModelRequest,
        model: str,
        started: float,
        first_free: bool,
    ) -> ModelResponse | None:
        attempt = 0
        while True:
            attempt += 1
            if not self._charge(attempt == 1 and first_free):
                self._last = "budget_exhausted"
                self._emit(request, "budget_exhausted", provider=provider_name, model=model, attempt=attempt)
                return None
            if not breaker.allow():
                self.session.avoided += 1
                self.session.circuit_opens = self.primary_breaker.opens + self.secondary_breaker.opens
                self._emit(
                    request,
                    "provider_request_failed",
                    provider=provider_name,
                    model=model,
                    attempt=attempt,
                    error_category="unavailable",
                    circuit_state=breaker.state,
                    reason="circuit_open",
                )
                self._last = "unavailable"
                return None
            cloned = replace(request, model=model)
            try:
                response = provider.complete(cloned)
            except Exception as exc:
                error = as_provider_error(exc)
                breaker.record_failure()
                self.session.circuit_opens = self.primary_breaker.opens + self.secondary_breaker.opens
                self._last = error.category
                self._emit(
                    request,
                    "provider_request_failed",
                    provider=provider_name,
                    model=model,
                    attempt=attempt,
                    error_category=error.category,
                    circuit_state=breaker.state,
                )
                if not is_retryable(error.category, self.session.policy.retryable):
                    return None
                delay = backoff_delay(
                    attempt,
                    self.session.policy,
                    self._rng,
                    error.retry_after_seconds,
                    self.session.clock.now() - started,
                )
                if delay is None:
                    self._emit(request, "retry_exhausted", provider=provider_name, model=model, attempt=attempt, error_category=error.category)
                    return None
                self.session.retries += 1
                self._emit(
                    request,
                    "retry_scheduled",
                    provider=provider_name,
                    model=model,
                    attempt=attempt,
                    error_category=error.category,
                    reason=error.category,
                )
                self.session.sleeper.sleep(delay)
                self._emit(request, "retry_completed", provider=provider_name, model=model, attempt=attempt + 1)
                continue
            breaker.record_success()
            if breaker.transitions and breaker.transitions[-1] == "circuit_closed":
                self._emit(request, "circuit_closed", provider=provider_name, model=model, circuit_state="CLOSED")
            return response

    def _charge(self, free: bool) -> bool:
        if free:
            return True
        calls = self.session.model_calls
        if calls is None:
            return True
        if calls[0] >= self.session.max_model_calls:
            return False
        calls[0] += 1
        return True

    def _emit(self, request: ModelRequest, event_type: str, **extra: object) -> None:
        calls = self.session.model_calls
        remaining = None
        if calls is not None:
            remaining = max(0, self.session.max_model_calls - calls[0])
        self.session.events.append(
            resilience_event(
                event_type,
                self.session.run_id,
                self.session.investigation_id,
                provider=extra.get("provider"),
                model=extra.get("model", request.model),
                error_category=extra.get("error_category"),
                attempt=extra.get("attempt"),
                remaining_budget=remaining,
                circuit_state=extra.get("circuit_state", self.primary_breaker.state),
                processing_mode=self.session.mode,
                reason=extra.get("reason"),
                operation_id=f"req-{self.session.investigation_id}-{request.agent}-{extra.get('attempt') or 1}",
            )
        )
