"""Gemini adapter. The API key is read only to construct the client and is never logged."""

import json
import time
from typing import Any

from pydantic import ValidationError

from app.config import Settings
from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelRequest, ModelResponse, ModelUsage


class GeminiProvider:
    """One Google Gen AI client. Retries stay off so this process owns the budget."""

    def __init__(self, settings: Settings) -> None:
        if not Settings.is_configured(settings.gemini_api_key):
            raise ProviderError("missing_configuration")
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise ProviderError("unavailable") from exc
        self._types = types
        key = settings.gemini_api_key.get_secret_value()  # type: ignore[union-attr]
        timeout_ms = max(1, int(settings.gemini_timeout_seconds * 1000))
        self._client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self._default_timeout = settings.gemini_timeout_seconds
        self._default_tokens = settings.gemini_max_output_tokens

    def complete(self, request: ModelRequest) -> ModelResponse:
        types = self._types
        started = time.perf_counter()
        try:
            response = self._client.models.generate_content(
                model=request.model,
                contents=json.dumps({"untrusted_payload": request.payload}, sort_keys=True),
                config=types.GenerateContentConfig(
                    system_instruction=request.system_instruction,
                    temperature=0,
                    max_output_tokens=min(request.max_output_tokens or self._default_tokens, self._default_tokens),
                    response_mime_type="application/json",
                    response_schema=request.schema,
                    thinking_config=types.ThinkingConfig(thinking_budget=0, include_thoughts=False),
                ),
            )
        except Exception as exc:
            raise _classify(exc) from None
        duration_ms = (time.perf_counter() - started) * 1000
        parsed_raw = getattr(response, "parsed", None)
        if parsed_raw is None:
            raise ProviderError("invalid_response")
        if hasattr(parsed_raw, "model_dump"):
            data = parsed_raw.model_dump()
        elif isinstance(parsed_raw, dict):
            data = parsed_raw
        else:
            raise ProviderError("invalid_response")
        try:
            data = request.schema.model_validate(data).model_dump()
        except ValidationError as exc:
            raise ProviderError("schema_validation") from exc
        return ModelResponse(
            parsed=data,
            model=request.model,
            duration_ms=duration_ms,
            finish_reason=_finish_reason(response),
            usage=_usage(response),
        )


def _classify(exc: Exception) -> ProviderError:
    name = type(exc).__name__
    if name in {"Cancelled", "CancelledError"}:
        category = "cancellation"
    elif name in {"TimeoutException", "ConnectTimeout", "ReadTimeout"} or isinstance(exc, TimeoutError):
        category = "timeout"
    else:
        code = getattr(exc, "code", None)
        status = getattr(exc, "status", None)
        if code == 504 or status == "DEADLINE_EXCEEDED":
            category = "timeout"
        elif status == "UNAVAILABLE":
            category = "unavailable"
        elif code in {401, 403}:
            category = "authentication"
        elif code == 429:
            category = "rate_limit"
        elif code == 402:
            category = "payment_required"
        elif code == 404 or status in {"NOT_FOUND", "MODEL_NOT_FOUND"}:
            category = "invalid_model"
        elif isinstance(code, int) and code >= 500:
            category = "unavailable"
        elif isinstance(code, int) and 400 <= code < 500:
            category = "invalid_response"
        else:
            category = "unavailable"
    return ProviderError(category, retry_after_seconds=_retry_after(exc))


def _retry_after(exc: Exception) -> float | None:
    value = getattr(exc, "retry_after", None)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value < 0 or value > 120:
        return None
    return float(value)


def _finish_reason(response: Any) -> str | None:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return None
    reason = getattr(candidates[0], "finish_reason", None)
    return str(reason) if reason is not None else None


def _usage(response: Any) -> ModelUsage:
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return ModelUsage()
    return ModelUsage(
        input_tokens=_optional_int(getattr(meta, "prompt_token_count", None)),
        output_tokens=_optional_int(getattr(meta, "candidates_token_count", None)),
        cost=None,
        cost_known=False,
    )


def _optional_int(value: Any) -> int | None:
    if type(value) is int and value >= 0:
        return value
    return None
