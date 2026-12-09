"""Scripted provider for tests. It does not open a network connection."""

import json
from typing import Any

from pydantic import ValidationError

from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelRequest, ModelResponse, ModelUsage


class FakeProvider:
    """Return the next scripted turn, error, or usage-bearing payload."""

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.calls: list[ModelRequest] = []

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.calls.append(request)
        if not self.script:
            raise ProviderError("invalid_response")
        item = self.script.pop(0)
        if isinstance(item, ProviderError):
            raise item
        if isinstance(item, Exception):
            raise ProviderError("unavailable")
        usage = ModelUsage()
        payload = item
        if isinstance(item, tuple):
            payload, usage = item
        try:
            parsed = request.schema.model_validate(payload).model_dump()
        except ValidationError as exc:
            raise ProviderError("schema_validation") from exc
        return ModelResponse(
            parsed=parsed,
            model=request.model,
            duration_ms=0.0,
            finish_reason="stop",
            usage=usage,
        )


def scripted_text(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True)
