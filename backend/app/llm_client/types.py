"""Provider-neutral model request and response."""

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel


@dataclass
class ModelUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost: float | None = None
    cost_known: bool = False


@dataclass
class ModelRequest:
    """Trusted instructions stay separate from the untrusted payload."""

    model: str
    system_instruction: str
    payload: dict[str, Any]
    schema: type[BaseModel]
    timeout_seconds: float
    max_output_tokens: int
    agent: str


@dataclass
class ModelResponse:
    parsed: dict[str, Any]
    model: str
    duration_ms: float
    finish_reason: str | None
    usage: ModelUsage = field(default_factory=ModelUsage)
