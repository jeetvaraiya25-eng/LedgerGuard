"""Chaos commands stay on synthetic inputs and do not read labels before the run."""

from pathlib import Path

from eval.chaos.cli import main
from eval.chaos.runner import run_scenario

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "eval" / "fixtures" / "ai_value"


def test_runner_source_does_not_open_labels() -> None:
    text = (ROOT / "eval" / "chaos" / "runner.py").read_text(encoding="utf-8")
    assert "labels.json" not in text
    assert "ground_truth" not in text


def test_list_and_one_scenario(capsys) -> None:
    assert main(["list"]) == 0
    listed = capsys.readouterr().out
    assert "primary_outage" in listed
    assert "checkpoint_corruption" in listed
    result = run_scenario("all_providers_unavailable", FIXTURE, 7)
    assert result["fake_provider"] is True
    assert result["wrongful_auto"] == 0
    assert result["integrity_violations"] == 0
    assert result["unaccounted"] == 0
    assert result["duplicate_ids"] == 0
    assert result["mode"] == "DETERMINISTIC_ONLY"
