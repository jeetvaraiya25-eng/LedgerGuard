"""The development fixture is graded with a fake provider. It is not a live model result."""

from pathlib import Path

from eval.harness.adapters.deterministic import DeterministicAdapter
from eval.harness.adapters.investigating import _prediction
from eval.harness.adapters.base import run_processing
from eval.harness.grade import grade_dataset
from eval.harness.load import load_adapter_request

FIXTURE = Path(__file__).resolve().parents[3] / "eval" / "fixtures" / "ai_value"


def test_fake_multi_agent_authorizes_only_the_explicit_partial(tmp_path):
    del tmp_path
    from app.llm_client import FakeProvider
    from app.orchestrator import InvestigationBudget, run_investigation

    request = load_adapter_request(FIXTURE)
    explicit = _finish(["rec-b001", "rec-b002", "rec-b003"], "rec-b003", 4000, 6000)
    silent = _finish(["rec-c001", "rec-c002", "rec-c003"], "rec-c003", 3000, 6000)
    ambiguous = _finish(["rec-d001", "rec-d002", "rec-d003"], "rec-d003", 5000, 0)
    provider = FakeProvider([explicit, {"verdict": "SUPPORTED"}, silent, {"verdict": "SUPPORTED"}, ambiguous, {"verdict": "SUPPORTED"}])
    run = run_investigation(
        request.records["bank_statement"],
        request.records["ledger"],
        request.records["invoice"],
        provider=provider,
        budget=InvestigationBudget(max_model_calls=6),
        mode="multi_agent",
    )
    document = {
        "adapter": {"name": "multi_agent", "role": "reference", "version": "1.0.0"},
        "predictions": [_prediction(decision, f"prd-mul-{number:06d}", "multi_agent") for number, decision in enumerate(run.decisions, start=1)],
        "processing": run_processing("multi_agent"),
        "schema_version": 1,
    }
    deterministic = grade_dataset(FIXTURE, DeterministicAdapter().reconcile(request))
    investigated = grade_dataset(FIXTURE, document)
    assert deterministic["safety"]["wrongful_auto_resolution_of_all"]["numerator"] == 0
    assert investigated["safety"]["wrongful_auto_resolution_of_all"]["numerator"] == 0
    assert investigated["integrity_violations"] == []
    assert investigated["metrics"]["scenario_accuracy"]["numerator"] > deterministic["metrics"]["scenario_accuracy"]["numerator"]
    assert run.integrity_authorized == 2


def _finish(record_ids, invoice_id, amount, outstanding):
    return {
        "action": "finish",
        "next_action": "propose_candidate",
        "allocation_record_ids": list(record_ids),
        "allocation_invoice_ids": [invoice_id] * len(record_ids),
        "allocation_amounts": [amount] * len(record_ids),
        "outstanding_cents": outstanding,
        "discrepancy_cents": 0,
    }
