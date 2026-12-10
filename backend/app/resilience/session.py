"""One run's resilience controls. Fault injection stays off unless a plan enables it."""

import random
from dataclasses import dataclass, field
from typing import Any

from app.resilience.clock import ManualClock, RecordingSleeper, SystemClock
from app.resilience.faults import FaultPlan, FaultyProvider
from app.resilience.retry import RetryPolicy
from app.resilience.routing import ProviderRouter


@dataclass
class RunSession:
    clock: Any = field(default_factory=SystemClock)
    sleeper: Any = None
    policy: RetryPolicy = field(default_factory=RetryPolicy)
    breaker_threshold: int = 3
    breaker_cooldown: float = 30.0
    secondary: Any = None
    secondary_model: str = ""
    fallback_model: str = ""
    faults: FaultPlan | None = None
    store: Any = None
    interrupt_stage: str | None = None
    interrupt_on_investigation: int = 0
    events: list[Any] = field(default_factory=list)
    mode: str = "NORMAL"
    retries: int = 0
    failovers: int = 0
    circuit_opens: int = 0
    avoided: int = 0
    model_calls: list[int] | None = None
    max_model_calls: int = 8
    precharged: bool = False
    rng_seed: int = 0
    run_id: str = "run"
    investigation_id: str = "run"
    last_checkpoint: dict[str, Any] | None = None
    interrupt_fired: bool = False
    checkpoint_version: int = 0

    def __post_init__(self) -> None:
        if self.sleeper is None:
            clock = self.clock if isinstance(self.clock, ManualClock) else None
            self.sleeper = RecordingSleeper(clock)


def prepare_provider(provider: Any, session: RunSession) -> Any:
    if provider is None:
        return None
    inner = provider
    if session.faults is not None and session.faults.enabled:
        inner = FaultyProvider(inner, session.faults, session.sleeper, random.Random(session.rng_seed))
    return ProviderRouter(inner, session, secondary=session.secondary, fallback_model=session.fallback_model)
