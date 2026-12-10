"""Single-agent and multi-agent adapters. They receive inputs only and do not read labels."""

import sys
from pathlib import Path
from typing import Any

_BACKEND = Path(__file__).resolve().parents[3] / "backend"
if _BACKEND.is_dir() and str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.config import get_settings
from app.llm_client import configured_provider
from app.orchestrator import InvestigationBudget, run_investigation
from eval.harness.adapters.base import AdapterRequest, item_processing, run_processing

SINGLE_NAME = "single_agent"
MULTI_NAME = "multi_agent"
ADAPTER_VERSION = "1.0.0"


class SingleAgentAdapter:
    """Deterministic matches, then one investigator. No verifier."""

    name = SINGLE_NAME
    version = ADAPTER_VERSION

    def __init__(self, provider: Any = None, budget: InvestigationBudget | None = None) -> None:
        self.provider = provider
        self.budget = budget

    def reconcile(self, request: AdapterRequest) -> dict[str, Any]:
        return _document(request, "single_agent", self.provider, self.budget)


class MultiAgentAdapter:
    """Deterministic matches, an investigator, and a separate verifier call."""

    name = MULTI_NAME
    version = ADAPTER_VERSION

    def __init__(self, provider: Any = None, budget: InvestigationBudget | None = None) -> None:
        self.provider = provider
        self.budget = budget

    def reconcile(self, request: AdapterRequest) -> dict[str, Any]:
        return _document(request, "multi_agent", self.provider, self.budget)


def _document(request: AdapterRequest, mode: str, provider: Any, budget: InvestigationBudget | None) -> dict[str, Any]:
    settings = get_settings()
    if provider is None and budget is None:
        active = configured_provider(settings)
    else:
        active = provider
    limits = budget or InvestigationBudget.from_settings(settings)
    run = run_investigation(
        request.records["bank_statement"],
        request.records["ledger"],
        request.records["invoice"],
        provider=active,
        budget=limits,
        mode=mode,  # type: ignore[arg-type]
        investigator_model=settings.gemini_model,
        verifier_model=settings.gemini_verifier_model,
    )
    processing = run_processing(mode)
    processing["failed_count"] = run.failed_count
    processing["timeouts"] = run.timeouts
    processing["model"] = {
        "calls": run.model_calls,
        "cost": None,
        "cost_known": False,
        "input_tokens": run.input_tokens,
        "output_tokens": run.output_tokens,
    }
    processing["retries"] = run.retries
    processing["fallbacks"] = run.failovers
    processing["integrity"] = {
        "authorized": run.integrity_authorized,
        "denied": run.integrity_denied,
        "duration_ms": run.integrity_duration_ms,
        "policy_version": "integrity-v1",
    }
    processing["resilience"] = {
        "avoided_calls": run.avoided_calls,
        "circuit_opens": run.circuit_opens,
        "interrupted": run.interrupted,
        "mode": run.processing_mode,
    }
    prefix = "prd-sgl" if mode == "single_agent" else "prd-mul"
    return {
        "adapter": {"name": mode, "role": "reference", "version": ADAPTER_VERSION},
        "predictions": [_prediction(decision, f"{prefix}-{number:06d}", mode) for number, decision in enumerate(run.decisions, start=1)],
        "processing": processing,
        "schema_version": 1,
    }


def _prediction(decision: Any, prediction_id: str, mode: str) -> dict[str, Any]:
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
        "prediction_id": prediction_id,
        "processing": item_processing(mode),
        "record_ids": list(decision.record_ids),
        "review_required": decision.review_required,
        "unmatched_record_ids": list(decision.unmatched_record_ids),
    }
