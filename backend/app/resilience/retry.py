"""One retry layer. The Gemini SDK retry stays at one attempt so loops do not nest."""

import random
from dataclasses import dataclass

from app.resilience.classify import RETRYABLE


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    initial_delay: float = 0.05
    max_delay: float = 2.0
    multiplier: float = 2.0
    jitter: float = 0.1
    deadline_seconds: float = 30.0
    retryable: frozenset[str] = RETRYABLE


def backoff_delay(
    attempt: int,
    policy: RetryPolicy,
    rng: random.Random,
    retry_after: float | None,
    elapsed: float,
) -> float | None:
    """Return the wait after a failed attempt, or None when another try is not allowed.

    `attempt` is the number of attempts already made, starting at 1.
    """
    if attempt >= policy.max_attempts:
        return None
    base = policy.initial_delay * (policy.multiplier ** (attempt - 1))
    base = min(policy.max_delay, base)
    spread = max(0.0, policy.jitter) * base
    delay = base + (rng.uniform(0.0, spread) if spread else 0.0)
    if retry_after is not None:
        delay = max(delay, retry_after)
    if elapsed + delay > policy.deadline_seconds:
        return None
    return delay
