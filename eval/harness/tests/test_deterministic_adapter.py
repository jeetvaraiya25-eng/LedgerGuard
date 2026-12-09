"""Adapter integration. The matcher is not given labels. v1 assertions are safety checks, not a stored answer key."""

from pathlib import Path

from eval.harness.run import run_adapter
from eval.harness.tests.handmade import (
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


def _ratio(report, name):
    metric = report["metrics"][name]
    return metric["numerator"], metric["denominator"]


def _safety(report, name):
    metric = report["safety"][name]
    return metric["numerator"], metric["denominator"]


def test_handmade_shapes_match_only_when_the_evidence_is_unique(tmp_path: Path) -> None:
    expectations = (
        (write_core, "scenario_accuracy", (2, 3)),
        (write_duplicate, "scenario_accuracy", (1, 1)),
        (write_split, "scenario_accuracy", (1, 1)),
        (write_batch, "scenario_accuracy", (1, 1)),
        (write_missing_bank, "scenario_accuracy", (1, 1)),
        (write_conflicting, "scenario_accuracy", (1, 1)),
        (write_amount_gap, "scenario_accuracy", (0, 1)),
        (write_unmatched, "scenario_accuracy", (0, 1)),
    )
    for writer, metric, expected in expectations:
        dataset = tmp_path / writer.__name__
        writer(dataset)
        report = run_adapter(dataset, "deterministic", tmp_path / f"out-{writer.__name__}")
        assert report["integrity_violations"] == []
        assert _safety(report, "wrongful_auto_resolution_of_all")[0] == 0
        assert _ratio(report, metric) == expected
        assert "overall_score" not in report


def test_core_partial_is_escalated_and_exact_and_ambiguous_are_kept(tmp_path: Path) -> None:
    dataset = tmp_path / "core"
    write_core(dataset)
    report = run_adapter(dataset, "deterministic", tmp_path / "out")
    breakdown = {row["scenario_type"]: row for row in report["scenario_breakdown"]}
    assert breakdown["exact_one_to_one"]["correct"] == 1
    assert breakdown["ambiguous"]["correct"] == 1
    assert breakdown["partial_payment"]["correct"] == 0
    assert breakdown["partial_payment"]["wrongful_auto_resolutions"] == 0
    assert _safety(report, "auto_resolution_coverage") == (1, 3)


def test_v1_development_sample_has_no_integrity_or_wrongful_auto(tmp_path: Path) -> None:
    report = run_adapter(V1, "deterministic", tmp_path / "v1")
    wrongful = report["safety"]["wrongful_auto_resolution_of_all"]
    assert wrongful["numerator"] == 0
    assert report["integrity_violations"] == []
    unaccounted = report["safety"]["unaccounted_record_rate"]
    assert unaccounted["numerator"] == 0
    assert report["adapter"]["name"] == "deterministic"
    assert report["benchmark_eligible"] is True
