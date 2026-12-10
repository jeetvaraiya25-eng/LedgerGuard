"""Versions and closed vocabularies for the evaluation harness."""

HARNESS_VERSION = "1.0.0"
PREDICTION_SCHEMA_VERSION = 1
EVALUATION_SCHEMA_VERSION = 1

DISPOSITIONS = ("matched", "exception", "needs_review", "failed")
LIFECYCLES = ("resolved", "escalated", "unresolved", "failed")
MODES = ("deterministic", "single_agent", "multi_agent", "abstain", "oracle_fixture")
ROLES = ("reference", "submitted", "oracle_fixture")
PROCESSING_STATUSES = ("completed", "failed", "timeout", "partial", "fallback")

# Latency percentiles need enough samples to mean anything.
P95_MIN_SAMPLES = 20
P99_MIN_SAMPLES = 100

EVIDENCE_FIELDS = (
    "amount_cents",
    "currency",
    "booked_on",
    "counterparty",
    "reference",
    "direction",
    "source_type",
)

LIMITATIONS = (
    "No composite score is produced. Safety, coverage, and accuracy are reported separately.",
    "An always-escalate run can show no wrongful auto-resolutions while scenario accuracy and coverage stay low.",
    "Natural-language explanation quality is not evaluated. There is no language-model judge.",
    "Process separation and directory separation are not access-control boundaries against untrusted code.",
    "Chaos experiments measure recovery. They are not part of the Phase 7 scenario score.",
    "The exact-match reference baseline is not the production matching engine.",
    "An oracle fixture reads ground truth and is not a reconciliation benchmark.",
)
