"""Local fault injection. It is off unless an experiment enables it.

Faults are raised in this process. They do not send extra traffic to a provider.
"""

from dataclasses import dataclass, field
from typing import Any

from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelRequest, ModelResponse
from app.tools.finance import ToolError


@dataclass
class FaultPlan:
    enabled: bool = False
    seed: int = 0
    sequence: list[str] = field(default_factory=list)
    by_request: dict[int, str] = field(default_factory=dict)
    by_agent: dict[str, str] = field(default_factory=dict)
    by_provider: dict[str, str] = field(default_factory=dict)
    by_stage: dict[str, str] = field(default_factory=dict)
    probability: float = 0.0
    max_occurrences: int | None = None
    delay_seconds: float = 0.0
    provider_name: str = "primary"


class FaultyProvider:
    """Wrap a provider and raise a category before the inner call when the plan says so."""

    def __init__(self, inner: Any, plan: FaultPlan, sleeper: Any | None = None, rng: Any | None = None) -> None:
        self.inner = inner
        self.plan = plan
        self.sleeper = sleeper
        self.rng = rng
        self.calls = 0
        self.faults = 0

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.calls += 1
        fault = self._fault(request)
        if fault == "delay":
            if self.sleeper is not None:
                self.sleeper.sleep(self.plan.delay_seconds)
            return self.inner.complete(request)
        if fault and fault != "ok":
            self.faults += 1
            raise ProviderError(fault)
        return self.inner.complete(request)

    def _fault(self, request: ModelRequest) -> str | None:
        if not self.plan.enabled:
            return None
        if self.plan.max_occurrences is not None and self.faults >= self.plan.max_occurrences:
            return None
        if self.calls in self.plan.by_request:
            return self.plan.by_request[self.calls]
        agent_fault = self.plan.by_agent.get(request.agent)
        if agent_fault:
            return agent_fault
        provider_fault = self.plan.by_provider.get(self.plan.provider_name)
        if provider_fault:
            return provider_fault
        if self.plan.sequence:
            index = self.calls - 1
            if index < len(self.plan.sequence):
                return self.plan.sequence[index]
            return self.plan.sequence[-1]
        if self.plan.probability > 0 and self.rng is not None and self.rng.random() < self.plan.probability:
            return "unavailable"
        return None


class FaultyTools:
    """Delay or fail a tool call. The inner tools still cannot see records outside the case."""

    def __init__(self, inner: Any, plan: FaultPlan, sleeper: Any | None = None) -> None:
        self.inner = inner
        self.plan = plan
        self.sleeper = sleeper
    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        stage = self.plan.by_stage.get("tool")
        if stage == "delay" and self.sleeper is not None:
            self.sleeper.sleep(self.plan.delay_seconds)
        if stage == "tool_failure":
            raise ToolError("tool_failure")
        return self.inner.call(name, arguments)

    @property
    def calls(self) -> list[str]:
        return self.inner.calls
