"""OpenAI-compatible chat adapter. The key is sent as a header and is never logged.

This is a second provider service. A different Gemini model name is not this adapter.
No model id is assumed to be available. Tests pass an HTTP transport and do not call a network.
"""

import json
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelRequest, ModelResponse, ModelUsage


class OpenAICompatibleProvider:
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not api_key.strip() or not model.strip():
            raise ProviderError("missing_configuration")
        root = _base_url(base_url)
        self.model = model
        self._client = httpx.Client(
            base_url=root,
            timeout=timeout_seconds,
            transport=transport,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    def complete(self, request: ModelRequest) -> ModelResponse:
        schema = request.schema.model_json_schema()
        body = {
            "max_completion_tokens": request.max_output_tokens,
            "messages": [
                {"role": "system", "content": request.system_instruction},
                {"role": "user", "content": json.dumps({"untrusted_payload": request.payload}, sort_keys=True)},
            ],
            "model": request.model or self.model,
            "response_format": {"type": "json_schema", "json_schema": {"name": "turn", "schema": schema, "strict": False}},
            "temperature": 0,
        }
        started = time.perf_counter()
        try:
            response = self._client.post("/chat/completions", json=body)
        except httpx.TimeoutException as exc:
            raise ProviderError("timeout") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("unavailable") from exc
        duration_ms = (time.perf_counter() - started) * 1000
        if response.status_code != 200:
            raise _status(response)
        try:
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
            data = json.loads(content)
            parsed = request.schema.model_validate(data).model_dump()
        except json.JSONDecodeError as exc:
            raise ProviderError("malformed_json") from exc
        except (KeyError, TypeError, IndexError) as exc:
            raise ProviderError("invalid_response") from exc
        except ValidationError as exc:
            raise ProviderError("schema_validation") from exc
        usage = payload.get("usage") if isinstance(payload, dict) else None
        return ModelResponse(
            parsed=parsed,
            model=request.model or self.model,
            duration_ms=duration_ms,
            finish_reason=_finish(payload),
            usage=_usage(usage),
        )

    def close(self) -> None:
        self._client.close()


def configured_secondary(settings: Settings) -> OpenAICompatibleProvider | None:
    if settings.secondary_provider.strip().lower() not in {"openai", "openai_compatible"}:
        return None
    if not Settings.is_configured(settings.secondary_api_key) or not settings.secondary_model.strip():
        return None
    key = settings.secondary_api_key.get_secret_value()  # type: ignore[union-attr]
    return OpenAICompatibleProvider(key, settings.secondary_model.strip(), settings.secondary_base_url)


def _base_url(value: str) -> str:
    parsed = urlparse(value.strip())
    host = parsed.hostname or ""
    if parsed.scheme == "https" and host:
        return value.rstrip("/")
    if parsed.scheme == "http" and host in {"localhost", "127.0.0.1"}:
        return value.rstrip("/")
    raise ProviderError("missing_configuration")


def _status(response: httpx.Response) -> ProviderError:
    code = response.status_code
    retry_after = _retry_after(response.headers.get("retry-after"))
    if code in {401, 403}:
        category = "authentication"
    elif code == 404:
        category = "invalid_model"
    elif code == 429:
        category = "rate_limit"
    elif code in {408, 504}:
        category = "timeout"
    elif code >= 500:
        category = "unavailable"
    elif code == 413:
        category = "context_limit"
    else:
        category = "invalid_response"
    return ProviderError(category, retry_after_seconds=retry_after)


def _retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        number = float(value.strip())
    except ValueError:
        return None
    if number < 0 or number > 120:
        return None
    return number


def _finish(payload: dict[str, Any]) -> str | None:
    try:
        reason = payload["choices"][0].get("finish_reason")
    except (KeyError, IndexError, AttributeError):
        return None
    return str(reason) if reason else None


def _usage(usage: Any) -> ModelUsage:
    if not isinstance(usage, dict):
        return ModelUsage()
    return ModelUsage(
        input_tokens=_optional_int(usage.get("prompt_tokens")),
        output_tokens=_optional_int(usage.get("completion_tokens")),
        cost=None,
        cost_known=False,
    )


def _optional_int(value: Any) -> int | None:
    if type(value) is int and value >= 0:
        return value
    return None
