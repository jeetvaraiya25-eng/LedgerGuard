"""Integrity verdicts. Arithmetic that passes is not the same thing as authorization."""

from dataclasses import dataclass, field
from typing import Any

POLICY_VERSION = "integrity-v1"
VERDICTS = frozenset({"PASS", "FAIL", "INSUFFICIENT_EVIDENCE", "CONFLICTING_EVIDENCE", "INVALID_PROPOSAL"})
OUTCOMES = frozenset({"RESOLVED_AUTO", "NEEDS_REVIEW", "GAP", "REJECTED", "FAILED"})


@dataclass
class IntegrityVerdict:
    verification_id: str
    proposal_id: str
    verdict: str
    rule_ids: list[str]
    passed_checks: list[str]
    failed_checks: list[str]
    warning_checks: list[str]
    record_ids: list[str]
    expected: dict[str, Any]
    actual: dict[str, Any]
    discrepancy_cents: int
    evidence_refs: list[str]
    next_action: str
    authorization_eligible: bool
    policy_version: str
    outcome: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "authorization_eligible": self.authorization_eligible,
            "actual": self.actual,
            "discrepancy_cents": self.discrepancy_cents,
            "evidence_refs": list(self.evidence_refs),
            "expected": self.expected,
            "failed_checks": list(self.failed_checks),
            "next_action": self.next_action,
            "outcome": self.outcome,
            "passed_checks": list(self.passed_checks),
            "policy_version": self.policy_version,
            "proposal_id": self.proposal_id,
            "record_ids": list(self.record_ids),
            "rule_ids": list(self.rule_ids),
            "verdict": self.verdict,
            "verification_id": self.verification_id,
            "warning_checks": list(self.warning_checks),
        }


@dataclass
class IntegrityEvent:
    event_type: str
    proposal_id: str
    record_ids: list[str]
    rule_id: str
    outcome: str
    detail: str
    policy_version: str = POLICY_VERSION


@dataclass
class GateResult:
    decisions: list[Any]
    verdicts: list[IntegrityVerdict] = field(default_factory=list)
    events: list[IntegrityEvent] = field(default_factory=list)
    committed_ids: set[str] = field(default_factory=set)
    authorized: int = 0
    denied: int = 0
    duration_ms: float = 0.0
