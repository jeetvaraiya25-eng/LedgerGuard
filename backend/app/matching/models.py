"""Canonical records and matcher decisions. Original amounts are never rewritten."""

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Record:
    record_id: str
    source_type: str
    amount_cents: int
    currency: str
    booked_on: date
    counterparty: str
    reference: str
    description: str
    direction: str
    account_id: str | None
    raw_row_hash: str
    normalized_counterparty: str
    normalized_reference: str

    def as_source(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "amount_cents": self.amount_cents,
            "booked_on": self.booked_on.isoformat(),
            "counterparty": self.counterparty,
            "currency": self.currency,
            "description": self.description,
            "direction": self.direction,
            "record_id": self.record_id,
            "reference": self.reference,
            "source_type": self.source_type,
        }


@dataclass(frozen=True)
class Allocation:
    record_id: str
    invoice_id: str
    amount_cents: int


@dataclass
class Decision:
    """One cluster the matcher is willing to emit. Auto-resolution is explicit."""

    record_ids: list[str]
    disposition: str
    lifecycle: str
    auto_resolved: bool
    review_required: bool
    groups: list[dict[str, Any]]
    outstanding_cents: int = 0
    discrepancy_cents: int = 0
    exception_type: str | None = None
    duplicate_record_ids: list[str] = field(default_factory=list)
    candidate_record_ids: list[str] = field(default_factory=list)
    unmatched_record_ids: list[str] = field(default_factory=list)
    counted_once_cents: int = 0
    rule_id: str = ""
    evidence: list[dict[str, Any]] = field(default_factory=list)
    explanation: str = ""
    investigation: dict[str, Any] | None = None
    scores: dict[str, Any] = field(default_factory=dict)


@dataclass
class MatchOutcome:
    decisions: list[Decision]
    investigations: list[dict[str, Any]]
    stats: dict[str, Any]
    config: dict[str, Any]


class MatchInputError(ValueError):
    """Malformed input. The message is a list of structured reasons."""

    def __init__(self, errors: list[dict[str, str]]) -> None:
        self.errors = errors
        super().__init__("\n".join(item["message"] for item in errors))
