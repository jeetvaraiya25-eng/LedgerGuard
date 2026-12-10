"""Fake-provider chaos experiments. They do not open label files before the run finishes."""

import sys
import time
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = _ROOT / "backend"
for _path in (_ROOT, _BACKEND):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelResponse, ModelUsage
from app.orchestrator import InvestigationBudget, run_investigation
from app.resilience.checkpoint import CheckpointError, FileCheckpointStore
from app.resilience.clock import ManualClock
from app.resilience.faults import FaultPlan
from app.resilience.retry import RetryPolicy
from app.resilience.session import RunSession
from app.workers.local import resume_local
from eval.harness.adapters.base import item_processing, run_processing
from eval.harness.load import load_adapter_request
from eval.harness.run import grade_predictions

SCENARIOS = (
    "rate_limit",
    "temporary_timeout",
    "permanent_timeout",
    "provider_unavailable",
    "primary_outage",
    "all_providers_unavailable",
    "malformed_json",
    "invalid_response",
    "truncated",
    "tool_failure",
    "tool_delay",
    "investigator_failure",
    "verifier_failure",
    "interrupted_run",
    "checkpoint_corruption",
    "duplicate_recovery",
    "budget_exhaustion",
    "partial_run",
)


class SchemaProvider:
    """Return a review turn for whichever schema the caller asked for."""

    def __init__(self, investigator: dict[str, Any] | None = None, verifier: dict[str, Any] | None = None) -> None:
        self.investigator = investigator or {"action": "finish", "next_action": "human_review"}
        self.verifier = verifier or {"verdict": "INSUFFICIENT_EVIDENCE"}
        self.calls: list[str] = []

    def complete(self, request: Any) -> ModelResponse:
        self.calls.append(request.agent)
        payload = self.verifier if request.schema.__name__ == "VerifierTurn" else self.investigator
        return ModelResponse(
            parsed=request.schema.model_validate(payload).model_dump(),
            model=request.model,
            duration_ms=0.0,
            finish_reason="stop",
            usage=ModelUsage(),
        )


class RaisingProvider:
    def __init__(self, category: str) -> None:
        self.category = category
        self.calls = 0

    def complete(self, request: Any) -> ModelResponse:
        self.calls += 1
        raise ProviderError(self.category)


def run_scenario(name: str, dataset: Path, seed: int, checkpoint_dir: Path | None = None) -> dict[str, Any]:
    if name not in SCENARIOS:
        raise ValueError("unknown_scenario")
    started = time.perf_counter()
    if name == "checkpoint_corruption":
        return _corrupt(dataset, seed, started, checkpoint_dir)
    request = load_adapter_request(dataset)
    bank = request.records["bank_statement"]
    ledger = request.records["ledger"]
    invoices = request.records["invoice"]
    session, provider, budget = _configure(name, seed, checkpoint_dir)
    run = run_investigation(bank, ledger, invoices, provider=provider, budget=budget, mode="multi_agent", session=session, run_id=f"chaos-{name}-{seed}")
    resumed = None
    if name in {"interrupted_run", "partial_run", "duplicate_recovery"} and session.last_checkpoint is not None:
        follow = _session(seed, checkpoint_dir)
        resumed = resume_local(bank, ledger, invoices, session.last_checkpoint, provider=provider, budget=budget, session=follow)
        if name == "duplicate_recovery" and follow.last_checkpoint is not None:
            second = resume_local(bank, ledger, invoices, follow.last_checkpoint, provider=SchemaProvider(), budget=budget, session=_session(seed, None))
            resumed = second
    elapsed_ms = (time.perf_counter() - started) * 1000
    graded_run = resumed or run
    report = grade_predictions(dataset, _document(graded_run))
    return _result(name, seed, dataset, graded_run, report, elapsed_ms, session)


def _configure(name: str, seed: int, checkpoint_dir: Path | None) -> tuple[RunSession, Any, InvestigationBudget]:
    session = _session(seed, checkpoint_dir)
    provider: Any = SchemaProvider()
    budget = InvestigationBudget(max_model_calls=40, max_seconds=30, max_tool_calls=2)
    if name == "rate_limit":
        session.faults = FaultPlan(enabled=True, sequence=["rate_limit", "ok"])
    elif name == "temporary_timeout":
        session.faults = FaultPlan(enabled=True, sequence=["timeout", "ok"])
    elif name == "permanent_timeout":
        session.faults = FaultPlan(enabled=True, sequence=["timeout"])
        session.policy = RetryPolicy(max_attempts=2, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5)
        session.breaker_threshold = 2
    elif name == "provider_unavailable":
        session.faults = FaultPlan(enabled=True, sequence=["unavailable"])
        session.policy = RetryPolicy(max_attempts=1, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5)
    elif name == "primary_outage":
        session.faults = FaultPlan(enabled=True, sequence=["unavailable"])
        session.policy = RetryPolicy(max_attempts=1, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5)
        session.secondary = SchemaProvider()
        session.secondary_model = "secondary-fixture"
    elif name == "all_providers_unavailable":
        session.faults = FaultPlan(enabled=True, sequence=["unavailable"])
        session.policy = RetryPolicy(max_attempts=1, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5)
        session.secondary = RaisingProvider("unavailable")
        session.secondary_model = "secondary-fixture"
    elif name == "malformed_json":
        session.faults = FaultPlan(enabled=True, sequence=["malformed_json", "ok"])
    elif name == "invalid_response":
        session.faults = FaultPlan(enabled=True, sequence=["invalid_response", "ok"])
    elif name == "truncated":
        session.faults = FaultPlan(enabled=True, sequence=["context_limit"])
        session.policy = RetryPolicy(max_attempts=1, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5)
    elif name == "tool_failure":
        session.faults = FaultPlan(enabled=True, by_stage={"tool": "tool_failure"})
        provider = SchemaProvider({"action": "tool", "tool_name": "get_record", "record_id": "rec-b001"})
    elif name == "tool_delay":
        session.faults = FaultPlan(enabled=True, by_stage={"tool": "delay"}, delay_seconds=0.25)
        provider = SchemaProvider({"action": "tool", "tool_name": "get_record", "record_id": "rec-b001"})
        budget = InvestigationBudget(max_model_calls=40, max_tool_calls=4)
    elif name == "investigator_failure":
        session.faults = FaultPlan(enabled=True, by_agent={"investigator": "unavailable"})
        session.policy = RetryPolicy(max_attempts=1, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5)
    elif name == "verifier_failure":
        session.faults = FaultPlan(enabled=True, by_agent={"verifier": "unavailable"})
        session.policy = RetryPolicy(max_attempts=1, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5)
    elif name == "interrupted_run":
        session.interrupt_stage = "after_investigator"
    elif name == "duplicate_recovery":
        session.interrupt_stage = "after_authorization"
    elif name == "budget_exhaustion":
        budget = InvestigationBudget(max_model_calls=1, max_seconds=30)
    elif name == "partial_run":
        session.interrupt_stage = "before_authorization"
    return session, provider, budget


def _session(seed: int, checkpoint_dir: Path | None) -> RunSession:
    clock = ManualClock()
    return RunSession(
        clock=clock,
        policy=RetryPolicy(max_attempts=2, initial_delay=0, max_delay=0, multiplier=1, jitter=0, deadline_seconds=5),
        breaker_threshold=4,
        breaker_cooldown=5,
        rng_seed=seed,
        store=FileCheckpointStore(checkpoint_dir) if checkpoint_dir else None,
        max_model_calls=40,
    )


def _corrupt(dataset: Path, seed: int, started: float, checkpoint_dir: Path | None) -> dict[str, Any]:
    directory = checkpoint_dir or Path("/tmp")
    store = FileCheckpointStore(directory)
    target = directory / "ckpt-corrupt.json"
    target.write_text("{", encoding="utf-8")
    category = "corrupt"
    try:
        store.load("ckpt-corrupt")
    except CheckpointError as exc:
        category = exc.category
    return {
        "checkpoint": category,
        "dataset": str(dataset),
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 3),
        "fake_provider": True,
        "integrity_violations": 0,
        "processing_mode": "NORMAL",
        "records": 0,
        "scenario": "checkpoint_corruption",
        "seed": seed,
        "status": "rejected" if category == "corrupt" else "failed",
        "unaccounted": 0,
        "wrongful_auto": 0,
    }


def _document(run: Any) -> dict[str, Any]:
    processing = run_processing("multi_agent")
    processing["retries"] = run.retries
    processing["fallbacks"] = run.failovers
    processing["failed_count"] = run.failed_count
    processing["timeouts"] = run.timeouts
    processing["status"] = "partial" if run.interrupted else "completed"
    return {
        "adapter": {"name": "multi_agent", "role": "reference", "version": "1.0.0"},
        "predictions": [_prediction(decision, number) for number, decision in enumerate(run.decisions, start=1)],
        "processing": processing,
        "schema_version": 1,
    }


def _prediction(decision: Any, number: int) -> dict[str, Any]:
    return {
        "auto_resolved": decision.auto_resolved,
        "candidate_record_ids": list(decision.candidate_record_ids),
        "confidence": None,
        "counted_once_cents": decision.counted_once_cents,
        "discrepancy_cents": decision.discrepancy_cents,
        "disposition": decision.disposition,
        "duplicate_record_ids": list(decision.duplicate_record_ids),
        "evidence": list(decision.evidence),
        "exception_type": decision.exception_type,
        "explanation": decision.explanation,
        "groups": decision.groups,
        "lifecycle": decision.lifecycle,
        "outstanding_cents": decision.outstanding_cents,
        "prediction_id": f"prd-chaos-{number:06d}",
        "processing": item_processing("multi_agent"),
        "record_ids": list(decision.record_ids),
        "review_required": decision.review_required,
        "unmatched_record_ids": list(decision.unmatched_record_ids),
    }


def _result(name: str, seed: int, dataset: Path, run: Any, report: dict[str, Any], elapsed_ms: float, session: RunSession) -> dict[str, Any]:
    scenario = report["metrics"]["scenario_accuracy"]
    safety = report["safety"]["wrongful_auto_resolution_of_all"]
    unaccounted = report["safety"]["unaccounted_record_rate"]
    coverage = report["safety"]["auto_resolution_coverage"]
    precision = report["metrics"]["allocation_precision"]
    recall = report["metrics"]["allocation_recall"]
    record_ids = [record_id for decision in run.decisions for record_id in decision.record_ids]
    return {
        "authorized": sum(1 for decision in run.decisions if decision.auto_resolved),
        "avoided_calls": run.avoided_calls,
        "checkpoint": run.checkpoint_id,
        "circuit_opens": run.circuit_opens,
        "coverage": f"{coverage['numerator']}/{coverage['denominator']}",
        "dataset": dataset.name,
        "duplicate_ids": len(record_ids) - len(set(record_ids)),
        "elapsed_ms": round(elapsed_ms, 3),
        "failovers": run.failovers,
        "injected_delay_s": round(sum(getattr(session.sleeper, "delays", []) or []), 3),
        "fake_provider": True,
        "integrity_violations": len(report["integrity_violations"]),
        "mode": run.processing_mode,
        "precision": f"{precision['numerator']}/{precision['denominator']}",
        "recall": f"{recall['numerator']}/{recall['denominator']}",
        "records": len(record_ids),
        "retries": run.retries,
        "scenario": name,
        "scenario_accuracy": f"{scenario['numerator']}/{scenario['denominator']}",
        "seed": seed,
        "status": "degraded" if run.processing_mode != "NORMAL" else "completed",
        "unaccounted": unaccounted["numerator"],
        "wrongful_auto": safety["numerator"],
    }
