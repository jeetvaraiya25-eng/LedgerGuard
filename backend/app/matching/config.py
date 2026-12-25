"""Tunable limits for the deterministic matcher. Scores are heuristics, not probabilities."""

from dataclasses import dataclass

from app.currency import SUPPORTED_CODES


@dataclass(frozen=True)
class MatchConfig:
    """Search and acceptance limits. Financial constraints are not softened by these knobs."""

    currencies: tuple[str, ...] = SUPPORTED_CODES
    # Auto small-date matches use 1..date_window_days. Wider gaps are not auto-settled.
    date_window_days: int = 4
    date_exception_max_days: int = 40
    # token_set_ratio on normalized names. Applied only with an equal normalized reference.
    party_threshold: float = 88.0
    party_margin: float = 8.0
    max_subset_size: int = 4
    max_subset_candidates: int = 8
    max_subset_checks: int = 500
