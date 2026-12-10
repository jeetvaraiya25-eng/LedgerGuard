"""Process-local circuit breaker. State is not shared across workers."""

import threading
from dataclasses import dataclass, field


@dataclass
class CircuitBreaker:
    name: str
    threshold: int
    cooldown: float
    clock: object
    state: str = "CLOSED"
    failures: int = 0
    opened_at: float | None = None
    probes: int = 0
    opens: int = 0
    transitions: list[str] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def allow(self) -> bool:
        with self._lock:
            if self.state == "CLOSED":
                return True
            if self.state == "OPEN":
                if self.opened_at is None or self.clock.now() - self.opened_at < self.cooldown:
                    return False
                self.state = "HALF_OPEN"
                self.probes = 0
                self.transitions.append("circuit_half_opened")
            if self.probes >= 1:
                return False
            self.probes += 1
            return True

    def record_success(self) -> None:
        with self._lock:
            self.failures = 0
            self.probes = 0
            if self.state != "CLOSED":
                self.state = "CLOSED"
                self.opened_at = None
                self.transitions.append("circuit_closed")

    def record_failure(self) -> None:
        with self._lock:
            self.failures += 1
            if self.state == "HALF_OPEN" or self.failures >= self.threshold:
                opened = self.state != "OPEN"
                self.state = "OPEN"
                self.opened_at = self.clock.now()
                self.probes = 0
                if opened:
                    self.opens += 1
                    self.transitions.append("circuit_opened")
