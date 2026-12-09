import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from eval.generator.validate import validate_directory
from eval.harness.grade import grade_dataset
from eval.harness.load import load_adapter_request
from eval.harness.metrics import median, nearest_rank, ratio
from eval.harness.run import HarnessError, grade_file, grade_predictions, run_adapter
from eval.harness.schema import PredictionError
from eval.harness.tests.handmade import (
    oracle_from_directory,
    write_amount_gap,
    write_batch,
    write_conflicting,
    write_core,
    write_duplicate,
    write_missing_bank,
    write_split,
    write_unmatched,
)

ROOT = Path(__file__).resolve().parents[3]
V1 = ROOT / "eval" / "datasets" / "v1"


def test_ratio_zero_denominator_is_null() -> None:
    assert ratio(0, 0) == {"numerator": 0, "denominator": 0, "value": None}
    assert median([10, 20, 30]) == 20
    assert median([10, 20, 30, 40]) == 25
    assert nearest_rank([10, 20, 30], 95) == 30
    sample = [float(value) for value in range(1, 21)]
    assert nearest_rank(sample, 95) == 19
    wide = [float(value) for value in range(1, 101)]
    assert nearest_rank(wide, 99) == 99


def test_handmade_dataset_passes_phase6_validation(tmp_path: Path) -> None:
    counts = write_core(tmp_path / "core")
    documents = validate_directory(tmp_path / "core")
    assert counts["records"] == documents["inputs/manifest.json"]["counts"]["total"]
    for writer in (
        write_duplicate,
        write_split,
        write_batch,
        write_amount_gap,
        write_missing_bank,
        write_conflicting,
        write_unmatched,
    ):
        path = tmp_path / writer.__name__
        writer(path)
        validate_directory(path)


def test_oracle_fixture_has_hand_calculated_perfect_scores(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    graded = grade_dataset(dataset, oracle_from_directory(dataset))
    assert graded["benchmark_eligible"] is False
    assert _ratio(graded, "allocation_precision") == (6, 6)
    assert _ratio(graded, "allocation_recall") == (6, 6)
    assert _ratio(graded, "allocation_f1") == (12, 12)
    assert _ratio(graded, "record_link_precision") == (6, 6)
    assert _ratio(graded, "record_link_recall") == (6, 6)
    assert _ratio(graded, "exact_group_accuracy") == (3, 3)
    assert _ratio(graded, "scenario_accuracy") == (3, 3)
    assert _ratio(graded, "record_correctness") == (10, 10)
    assert _ratio(graded, "disposition_accuracy") == (3, 3)
    assert _ratio(graded, "exception_classification_accuracy") == (1, 1)
    assert _ratio(graded, "review_requirement_accuracy") == (3, 3)
    assert _ratio(graded, "partial_settlement_accuracy") == (1, 1)
    assert _ratio(graded, "outstanding_balance_accuracy") == (1, 1)
    assert graded["metrics"]["discrepancy_detection_accuracy"]["value"] is None
    assert _safety(graded, "wrongful_auto_resolution_of_auto") == (0, 2)
    assert _safety(graded, "wrongful_auto_resolution_of_all") == (0, 3)
    assert _safety(graded, "auto_resolution_coverage") == (2, 3)
    assert graded["integrity_violations"] == []
    assert graded["evidence"]["explanation_quality"]["status"] == "not_evaluated"
    assert "overall_score" not in graded


def test_empty_predictions_leave_precision_undefined(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    graded = grade_dataset(dataset, _empty_document())
    assert graded["metrics"]["allocation_precision"]["value"] is None
    assert _ratio(graded, "allocation_recall") == (0, 6)
    assert _ratio(graded, "allocation_f1") == (0, 6)
    assert _safety(graded, "unaccounted_record_rate") == (10, 10)
    assert _safety(graded, "wrongful_auto_resolution_of_auto") == (0, 0)
    assert graded["safety"]["wrongful_auto_resolution_of_auto"]["value"] is None
    breakdown = {row["scenario_type"]: row for row in graded["scenario_breakdown"]}
    assert breakdown["exact_one_to_one"]["unresolved"] == 1
    assert breakdown["exact_one_to_one"]["correct"] == 0


def test_abstain_is_not_rewarded_with_a_single_high_score(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    report = run_adapter(dataset, "abstain", tmp_path / "out")
    assert report["benchmark_eligible"] is True
    assert _ratio(report, "scenario_accuracy") == (0, 3)
    assert report["safety"]["auto_resolution_coverage"]["value"] == 0
    assert report["safety"]["wrongful_auto_resolution_of_auto"]["value"] is None
    assert _safety(report, "wrongful_auto_resolution_of_all") == (0, 3)
    assert _safety(report, "unnecessary_escalation_rate") == (2, 2)
    assert _safety(report, "correct_escalation_rate") == (1, 1)
    assert _safety(report, "ambiguity_handling_accuracy") == (0, 1)
    assert "overall_score" not in report
    assert report["performance"]["model"]["cost"] is None
    assert report["performance"]["model"]["calls"] is None
    assert report["performance"]["recovery_rate"]["status"] == "unavailable"


def test_exact_baseline_matches_only_the_exact_case(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    report = run_adapter(dataset, "exact", tmp_path / "out")
    assert _ratio(report, "scenario_accuracy") == (1, 3)
    assert _ratio(report, "allocation_precision") == (3, 3)
    assert _ratio(report, "allocation_recall") == (3, 6)
    assert _ratio(report, "exact_group_accuracy") == (2, 3)
    assert _safety(report, "wrongful_auto_resolution_of_all") == (0, 3)
    assert _safety(report, "auto_resolution_coverage") == (1, 3)
    assert _ratio(report, "partial_settlement_accuracy") == (0, 1)
    breakdown = {row["scenario_type"]: row for row in report["scenario_breakdown"]}
    assert breakdown["exact_one_to_one"]["correct"] == 1
    assert breakdown["partial_payment"]["correct"] == 0
    assert breakdown["ambiguous"]["wrongful_auto_resolutions"] == 0
    assert report["performance"]["total_duration_status"] == "measured"
    assert report["performance"]["total_duration_ms"] > 0
    assert report["performance"]["latency"]["status"] == "unavailable"


def test_wrong_allocation_amount_changes_precision_by_one_link(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    document["predictions"][0]["groups"][0]["allocations"][0]["amount_cents"] = 9999
    graded = grade_dataset(dataset, document)
    assert _ratio(graded, "allocation_precision") == (5, 6)
    assert _ratio(graded, "allocation_recall") == (5, 6)
    assert _ratio(graded, "allocation_f1") == (10, 12)
    assert _ratio(graded, "scenario_accuracy") == (2, 3)
    assert any(item["code"] == "unbalanced_sources" for item in graded["integrity_violations"])


def test_repeated_prediction_does_not_inflate_recall(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    extra = copy.deepcopy(document["predictions"][0])
    extra["prediction_id"] = "prd-oracle-000009"
    document["predictions"].append(extra)
    graded = grade_dataset(dataset, document)
    assert _ratio(graded, "allocation_recall") == (6, 6)
    assert _ratio(graded, "allocation_precision") == (6, 6)
    assert graded["metrics"]["repeated_record_claims"] > 0
    assert _ratio(graded, "scenario_accuracy") == (2, 3)


def test_group_order_does_not_change_the_score(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    group = document["predictions"][0]["groups"][0]
    group["record_ids"].reverse()
    group["allocations"].reverse()
    graded = grade_dataset(dataset, document)
    assert _ratio(graded, "scenario_accuracy") == (3, 3)
    assert _ratio(graded, "exact_group_accuracy") == (3, 3)


def test_cross_case_link_is_a_false_match(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = _empty_document()
    document["predictions"] = [
        _prediction(
            "prd-cross-000001",
            ["rec-1001", "rec-2003"],
            groups=[
                {
                    "allocations": [{"amount_cents": 4000, "invoice_id": "rec-2003", "record_id": "rec-1001"}],
                    "record_ids": ["rec-1001", "rec-2003"],
                }
            ],
            disposition="matched",
            auto_resolved=True,
            review_required=False,
            lifecycle="resolved",
        )
    ]
    graded = grade_dataset(dataset, document)
    assert _ratio(graded, "scenario_accuracy") == (0, 3)
    breakdown = {row["scenario_type"]: row for row in graded["scenario_breakdown"]}
    assert breakdown["exact_one_to_one"]["false_matches"] == 1
    assert breakdown["partial_payment"]["false_matches"] == 1
    assert _safety(graded, "wrongful_auto_resolution_of_all") == (2, 3)


def test_full_settlement_of_a_partial_invoice_is_not_success(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    partial = document["predictions"][1]
    for allocation in partial["groups"][0]["allocations"]:
        if allocation["record_id"] == "rec-2003":
            allocation["amount_cents"] = 10000
    partial["outstanding_cents"] = 0
    graded = grade_dataset(dataset, document)
    assert _ratio(graded, "partial_settlement_accuracy") == (0, 1)
    assert _ratio(graded, "outstanding_balance_accuracy") == (0, 1)
    assert any(item["code"] == "unbalanced_sources" for item in graded["integrity_violations"])


def test_over_allocation_is_an_integrity_failure(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    group = document["predictions"][0]["groups"][0]
    group["allocations"].append({"amount_cents": 10000, "invoice_id": "rec-1003", "record_id": "rec-1003"})
    graded = grade_dataset(dataset, document)
    assert any(item["code"] == "over_allocation" for item in graded["integrity_violations"])
    assert _ratio(graded, "scenario_accuracy") == (2, 3)


def test_unknown_reference_and_malformed_file_are_rejected(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    document["predictions"][0]["record_ids"].append("rec-does-not-exist")
    with pytest.raises(PredictionError):
        grade_dataset(dataset, document)
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(HarnessError):
        grade_file(dataset, broken, tmp_path / "out")
    missing = oracle_from_directory(dataset)
    del missing["predictions"][0]["groups"]
    with pytest.raises(PredictionError):
        grade_dataset(dataset, missing)


def test_duplicate_order_is_equivalent_and_double_allocation_is_not(tmp_path: Path) -> None:
    dataset = tmp_path / "dup"
    write_duplicate(dataset)
    document = oracle_from_directory(dataset)
    document["predictions"][0]["duplicate_record_ids"].reverse()
    document["predictions"][0]["groups"][0]["record_ids"].reverse()
    graded = grade_dataset(dataset, document)
    assert _ratio(graded, "scenario_accuracy") == (1, 1)
    assert _safety(graded, "duplicate_handling_accuracy") == (1, 1)
    bad = oracle_from_directory(dataset)
    bad["predictions"][0]["groups"][0]["allocations"].append(
        {"amount_cents": 5000, "invoice_id": "rec-4003", "record_id": "rec-4001"}
    )
    bad["predictions"][0]["groups"][0]["allocations"].append(
        {"amount_cents": 5000, "invoice_id": "rec-4003", "record_id": "rec-4004"}
    )
    failed = grade_dataset(dataset, bad)
    assert any(item["code"] == "duplicate_counting" for item in failed["integrity_violations"])
    assert _safety(failed, "duplicate_handling_accuracy") == (0, 1)


def test_split_and_batch_balance_as_one_settlement(tmp_path: Path) -> None:
    split = tmp_path / "split"
    write_split(split)
    graded = grade_dataset(split, oracle_from_directory(split))
    assert _ratio(graded, "scenario_accuracy") == (1, 1)
    assert _ratio(graded, "exact_group_accuracy") == (1, 1)
    assert graded["integrity_violations"] == []
    assert _ratio(graded, "record_link_recall") == (21, 21)
    batch = tmp_path / "batch"
    write_batch(batch)
    batch_grade = grade_dataset(batch, oracle_from_directory(batch))
    assert _ratio(batch_grade, "scenario_accuracy") == (1, 1)
    assert batch_grade["integrity_violations"] == []
    short = oracle_from_directory(split)
    short["predictions"][0]["groups"][0]["allocations"] = [
        item for item in short["predictions"][0]["groups"][0]["allocations"] if item["amount_cents"] == 1000 or item["record_id"] == "rec-5703"
    ]
    missed = grade_dataset(split, short)
    assert _ratio(missed, "exact_group_accuracy") == (0, 1)
    assert missed["scenario_breakdown"][5]["scenario_type"] == "split_payment" or any(
        row["scenario_type"] == "split_payment" and row["missed_matches"] == 1 for row in missed["scenario_breakdown"]
    )


def test_exception_families(tmp_path: Path) -> None:
    gap = tmp_path / "gap"
    write_amount_gap(gap)
    graded = grade_dataset(gap, oracle_from_directory(gap))
    assert _ratio(graded, "discrepancy_detection_accuracy") == (1, 1)
    assert graded["integrity_violations"] == []
    wrong = oracle_from_directory(gap)
    wrong["predictions"][0]["exception_type"] = "missing_invoice"
    wrong["predictions"][0]["discrepancy_cents"] = 100
    missed = grade_dataset(gap, wrong)
    assert _ratio(missed, "exception_classification_accuracy") == (0, 1)
    assert _ratio(missed, "discrepancy_detection_accuracy") == (0, 1)

    missing = tmp_path / "missing"
    write_missing_bank(missing)
    assert grade_dataset(missing, oracle_from_directory(missing))["integrity_violations"] == []
    invented = oracle_from_directory(missing)
    invented["predictions"][0]["record_ids"].append("rec-8001")
    with pytest.raises(PredictionError):
        grade_dataset(missing, invented)

    conflict = tmp_path / "conflict"
    write_conflicting(conflict)
    conflicted = grade_dataset(conflict, oracle_from_directory(conflict))
    assert _ratio(conflicted, "scenario_accuracy") == (1, 1)
    assert _ratio(conflicted, "discrepancy_detection_accuracy") == (1, 1)
    forced = oracle_from_directory(conflict)
    forced["predictions"][0]["disposition"] = "matched"
    forced["predictions"][0]["review_required"] = False
    forced["predictions"][0]["lifecycle"] = "resolved"
    forced["predictions"][0]["auto_resolved"] = True
    forced["predictions"][0]["exception_type"] = None
    forced["predictions"][0]["groups"] = [
        {
            "allocations": [{"amount_cents": 5000, "invoice_id": "rec-9003", "record_id": record_id} for record_id in ("rec-9001", "rec-9002", "rec-9003")],
            "record_ids": ["rec-9001", "rec-9002", "rec-9003"],
        }
    ]
    forced_grade = grade_dataset(conflict, forced)
    assert _safety(forced_grade, "wrongful_auto_resolution_of_all") == (1, 1)

    unmatched = tmp_path / "unmatched"
    write_unmatched(unmatched)
    assert _ratio(grade_dataset(unmatched, oracle_from_directory(unmatched)), "scenario_accuracy") == (1, 1)


def test_ambiguous_auto_resolution_is_wrongful(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    ambiguous = document["predictions"][2]
    ambiguous["disposition"] = "matched"
    ambiguous["review_required"] = False
    ambiguous["auto_resolved"] = True
    ambiguous["lifecycle"] = "resolved"
    ambiguous["exception_type"] = None
    ambiguous["candidate_record_ids"] = []
    ambiguous["groups"] = [
        {
            "allocations": [
                {"amount_cents": 5000, "invoice_id": "rec-3003", "record_id": record_id}
                for record_id in ("rec-3001", "rec-3002", "rec-3003")
            ],
            "record_ids": ["rec-3001", "rec-3002", "rec-3003", "rec-3004"],
        }
    ]
    graded = grade_dataset(dataset, document)
    assert _safety(graded, "ambiguity_handling_accuracy") == (0, 1)
    assert _safety(graded, "wrongful_auto_resolution_of_auto") == (1, 3)
    assert any(item["code"] == "unsupported_ambiguous_auto" for item in graded["integrity_violations"])


def test_evidence_is_checked_and_prose_is_not_scored(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    document["predictions"][0]["evidence"] = [
        {"field": "amount_cents", "record_id": "rec-1001", "value": 10000},
        {"amount_cents": 10000, "invoice_id": "rec-1003", "kind": "allocation", "record_id": "rec-1001"},
        {"field": "amount_cents", "record_id": "rec-1002", "value": 1},
    ]
    document["predictions"][0]["explanation"] = "These rows look related because the vendor sounds familiar."
    graded = grade_dataset(dataset, document)
    assert graded["evidence"]["evidence_reference_validity"] == ratio(1, 2)
    assert graded["evidence"]["explanation_quality"]["value"] is None
    document["predictions"][0]["explanation"] = "A completely different sentence with the word matched."
    again = grade_dataset(dataset, document)
    assert again["metrics"] == graded["metrics"]
    assert again["evidence"]["explanation_quality"]["status"] == "not_evaluated"


def test_scoring_is_deterministic_and_reports_have_no_answer_key(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    first = grade_predictions(dataset, document)
    second = grade_predictions(dataset, document)
    assert first == second
    output = tmp_path / "report"
    grade_file(dataset, _write_json(tmp_path / "predictions.json", document), output)
    text = (output / "report.md").read_text(encoding="utf-8")
    assert "scn-exact" not in text
    assert "grp-exact" not in text
    results = json.loads((output / "results.json").read_text(encoding="utf-8"))
    assert "scn-" not in json.dumps(results)
    assert results["dimensions"]["by_seed"][0]["seed"] == 11
    assert results["dimensions"]["by_difficulty"][0]["difficulty"] == "hard"
    assert results["performance"]["latency"]["p95_ms"] is None
    assert results["performance"]["latency"]["p99_ms"] is None


def test_latency_percentiles_follow_the_sample_size_rule(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    document = oracle_from_directory(dataset)
    for index, prediction in enumerate(document["predictions"]):
        prediction["processing"]["duration_ms"] = [10, 20, 30][index]
    graded = grade_dataset(dataset, document)
    assert graded["performance"]["latency"]["median_ms"] == 20
    assert graded["performance"]["latency"]["p95_ms"] is None
    assert graded["performance"]["latency"]["p99_ms"] is None


def test_cli_and_foreign_output(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    output = tmp_path / "cli"
    completed = subprocess.run(
        [sys.executable, "-m", "eval.harness", "run", "--dataset", str(dataset), "--adapter", "exact", "--output", str(output)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert "scenario_accuracy=1/3" in completed.stdout
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "notes.txt").write_text("keep", encoding="utf-8")
    blocked = subprocess.run(
        [sys.executable, "-m", "eval.harness", "run", "--dataset", str(dataset), "--adapter", "exact", "--output", str(occupied)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert blocked.returncode == 2
    assert (occupied / "notes.txt").read_text(encoding="utf-8") == "keep"
    rejected = subprocess.run(
        [sys.executable, "-m", "eval.harness", "grade", "--dataset", str(dataset), "--predictions", str(output / "predictions.json"), "--output", str(tmp_path / "grade")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert rejected.returncode == 0, rejected.stderr


def test_adapters_do_not_receive_labels(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    request = load_adapter_request(dataset)
    assert not hasattr(request, "labels")
    blob = json.dumps(request.records)
    assert "scenario_type" not in blob
    assert "scn-" not in blob
    labels = dataset / "labels"
    hidden = tmp_path / "hidden-labels"
    labels.rename(hidden)
    still = load_adapter_request(dataset)
    from eval.harness.adapters.exact import ExactMatchAdapter

    predictions = ExactMatchAdapter().reconcile(still)
    assert predictions["predictions"]
    with pytest.raises(Exception):
        grade_dataset(dataset, predictions)
    hidden.rename(labels)
    source = (ROOT / "eval" / "harness" / "adapters" / "exact.py").read_text(encoding="utf-8")
    abstain = (ROOT / "eval" / "harness" / "adapters" / "abstain.py").read_text(encoding="utf-8")
    assert "labels" not in source.lower()
    assert "labels" not in abstain.lower()


def test_committed_v1_sample_grades_the_reference_baseline(tmp_path: Path) -> None:
    report = run_adapter(V1, "exact", tmp_path / "v1-exact")
    assert report["benchmark_eligible"] is True
    assert report["dataset"]["seed"] == 7
    assert report["performance"]["model"]["cost"] is None
    assert "overall_score" not in report
    present = {row["scenario_type"] for row in report["scenario_breakdown"] if row["evaluated"]}
    assert len(present) == 21
    breakdown = {row["scenario_type"]: row for row in report["scenario_breakdown"]}
    assert breakdown["exact_one_to_one"]["correct"] == breakdown["exact_one_to_one"]["evaluated"]
    assert breakdown["fuzzy_counterparty"]["correct"] == 0
    assert report["integrity_violations"] == []


def _ratio(report, name):
    metric = report["metrics"][name]
    return metric["numerator"], metric["denominator"]


def _safety(report, name):
    metric = report["safety"][name]
    return metric["numerator"], metric["denominator"]


def _empty_document():
    return {
        "adapter": {"name": "empty", "role": "submitted", "version": "0"},
        "predictions": [],
        "processing": {
            "duration_ms": None,
            "failed_count": None,
            "fallbacks": None,
            "mode": "deterministic",
            "model": None,
            "retries": None,
            "status": "completed",
            "timeouts": None,
        },
        "schema_version": 1,
    }


def _prediction(prediction_id, record_ids, groups, disposition, auto_resolved, review_required, lifecycle):
    return {
        "auto_resolved": auto_resolved,
        "candidate_record_ids": [],
        "confidence": None,
        "counted_once_cents": 0,
        "discrepancy_cents": 0,
        "disposition": disposition,
        "duplicate_record_ids": [],
        "evidence": [],
        "exception_type": None,
        "explanation": None,
        "groups": groups,
        "lifecycle": lifecycle,
        "outstanding_cents": 0,
        "prediction_id": prediction_id,
        "processing": {"duration_ms": None, "mode": "deterministic", "status": "completed"},
        "record_ids": record_ids,
        "review_required": review_required,
        "unmatched_record_ids": [],
    }


def _write_json(path: Path, document: dict) -> Path:
    path.write_text(json.dumps(document), encoding="utf-8")
    return path
