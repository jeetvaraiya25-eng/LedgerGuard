"""Deterministic reconciliation. This package does not call a model or read labels."""

from app.matching.config import MatchConfig
from app.matching.models import MatchInputError, MatchOutcome
from app.matching.pipeline import reconcile

__all__ = ["MatchConfig", "MatchInputError", "MatchOutcome", "reconcile"]
