import json
import subprocess
import sys
from pathlib import Path

import pytest

from eval.generator.build import build_dataset_documents
from eval.generator.generate import ConfigError, generate_dataset, make_config
from eval.generator.spec import (
    AMBIGUOUS,
    CONFLICTING,
    CONSISTENT,
    DATE_WINDOW_DAYS,
    DUPLICATE_BANK,
    EXACT,
    PARTIAL,
    RECORD_COUNTS,
    SCENARIO_TYPES,
    SOURCE_BANK,
    SOURCE_INVOICE,
    SOURCE_LEDGER,
)
from eval.generator.validate import DatasetError, validate_directory

ROOT = Path(__file__).resolve().parents[3]


def _config(tmp_path: Path, **overrides):
    values = {
        "seed": 7,
        "difficulty": "hard",
        "output_dir": tmp_path / "dataset",
        "preset": "small",
        "cover_scenarios": True,
        "split": "development",
    }
    values.update(overrides)
    return make_config(**values)


def _case(documents: dict, scenario_type: str) -> dict:
    matches = [case for case in documents["labels/labels.json"]["cases"] if case["scenario_type"] == scenario_type]
    assert matches
    return matches[0]


def _records(documents: dict) -> dict:
    found = {}
    for name in ("inputs/bank.json", "inputs/ledger.json", "inputs/invoices.json"):
        for record in documents[name]["records"]:
            found[record["record_id"]] = record
    return found


def test_every_scenario_type_validates_and_has_its_record_count(tmp_path: Path) -> None:
    summary = generate_dataset(_config(tmp_path))
    documents = validate_directory(tmp_path / "dataset")
    present = {case["scenario_type"] for case in documents["labels/labels.json"]["cases"]}
    assert present == set(SCENARIO_TYPES)
    for scenario_type in SCENARIO_TYPES:
        case = _case(documents, scenario_type)
        assert len(_member_ids(case)) == RECORD_COUNTS[scenario_type]
    assert summary["counts"]["total"] == documents["inputs/manifest.json"]["counts"]["total"]


def _member_ids(case: dict) -> list[str]:
    found = []
    for group in case["groups"]:
        found.extend(group["record_ids"])
    found.extend(case["candidate_record_ids"])
    found.extend(case["unmatched_record_ids"])
    return found


def test_financial_rules_for_partial_duplicate_ambiguous_and_missing(tmp_path: Path) -> None:
    generate_dataset(_config(tmp_path))
    documents = validate_directory(tmp_path / "dataset")
    records = _records(documents)

    partial = _case(documents, PARTIAL)
    invoice_id = next(record_id for record_id in partial["groups"][0]["record_ids"] if records[record_id]["source_type"] == SOURCE_INVOICE)
    allocated = sum(item["amount_cents"] for item in partial["groups"][0]["allocations"] if item["record_id"] == invoice_id)
    assert allocated + partial["outstanding_cents"] == records[invoice_id]["amount_cents"]
    assert partial["outstanding_cents"] > 0

    duplicate = _case(documents, DUPLICATE_BANK)
    assert len(duplicate["duplicate_record_ids"]) == 2
    left, right = duplicate["duplicate_record_ids"]
    assert records[left]["raw_row_hash"] == records[right]["raw_row_hash"]
    allocated_ids = {item["record_id"] for group in duplicate["groups"] for item in group["allocations"]}
    assert left not in allocated_ids and right not in allocated_ids
    assert duplicate["counted_once_cents"] == records[left]["amount_cents"]

    ambiguous = _case(documents, AMBIGUOUS)
    assert ambiguous["groups"] == []
    assert ambiguous["disposition"] == "needs_review"
    invoices = [records[record_id] for record_id in ambiguous["candidate_record_ids"] if records[record_id]["source_type"] == SOURCE_INVOICE]
    assert len(invoices) >= 2
    assert len({invoice["amount_cents"] for invoice in invoices}) == 1

    conflicting = _case(documents, CONFLICTING)
    assert conflicting["groups"] == []
    assert conflicting["discrepancy_cents"] > 0

    for scenario_type, absent in (
        ("missing_bank", SOURCE_BANK),
        ("missing_ledger", SOURCE_LEDGER),
        ("missing_invoice", SOURCE_INVOICE),
    ):
        case = _case(documents, scenario_type)
        assert all(records[record_id]["source_type"] != absent for record_id in _member_ids(case))
        assert all(not group["allocations"] for group in case["groups"])


def test_inputs_do_not_contain_label_tokens_and_records_are_shuffled(tmp_path: Path) -> None:
    generate_dataset(_config(tmp_path))
    documents = validate_directory(tmp_path / "dataset")
    for relative in ("inputs/bank.json", "inputs/ledger.json", "inputs/invoices.json", "inputs/manifest.json"):
        text = (tmp_path / "dataset" / relative).read_text(encoding="utf-8")
        for token in (*SCENARIO_TYPES, "needs_review", "scn-", "grp-", "ground_truth"):
            assert token not in text
    bank_ids = [record["record_id"] for record in documents["inputs/bank.json"]["records"]]
    assert bank_ids != sorted(bank_ids)


def test_same_settings_are_byte_identical_and_other_seeds_differ(tmp_path: Path) -> None:
    first = tmp_path / "one"
    second = tmp_path / "two"
    third = tmp_path / "three"
    generate_dataset(_config(tmp_path, output_dir=first, seed=11, cover_scenarios=False, preset=None, scenario_count=12))
    generate_dataset(_config(tmp_path, output_dir=second, seed=11, cover_scenarios=False, preset=None, scenario_count=12))
    generate_dataset(_config(tmp_path, output_dir=third, seed=12, cover_scenarios=False, preset=None, scenario_count=12))
    for relative in (
        "inputs/bank.json",
        "inputs/ledger.json",
        "inputs/invoices.json",
        "inputs/manifest.json",
        "labels/labels.json",
        "labels/manifest.json",
    ):
        assert (first / relative).read_bytes() == (second / relative).read_bytes()
        assert (first / "inputs/bank.json").read_bytes() != (third / "inputs/bank.json").read_bytes()


def test_difficulty_changes_the_mix_not_only_the_size(tmp_path: Path) -> None:
    easy = build_dataset_documents(
        make_config(seed=3, difficulty="easy", output_dir=tmp_path / "easy", scenario_count=80, cover_scenarios=False)
    )
    hard = build_dataset_documents(
        make_config(seed=3, difficulty="hard", output_dir=tmp_path / "hard", scenario_count=80, cover_scenarios=False)
    )

    def fraction(document: dict) -> float:
        cases = document["labels"]["cases"]
        clean = sum(1 for case in cases if case["scenario_type"] in {EXACT, CONSISTENT})
        return clean / len(cases)

    assert fraction(easy) > fraction(hard) + 0.25
    assert AMBIGUOUS not in {case["scenario_type"] for case in easy["labels"]["cases"]}
    assert CONFLICTING in {case["scenario_type"] for case in hard["labels"]["cases"]} or PARTIAL in {
        case["scenario_type"] for case in hard["labels"]["cases"]
    }


def test_holdout_split_differs_from_development(tmp_path: Path) -> None:
    development = build_dataset_documents(
        make_config(seed=5, difficulty="medium", output_dir=tmp_path / "dev", scenario_count=15, split="development")
    )
    holdout = build_dataset_documents(
        make_config(seed=5, difficulty="medium", output_dir=tmp_path / "hold", scenario_count=15, split="holdout")
    )
    assert development["inputs"][SOURCE_BANK] != holdout["inputs"][SOURCE_BANK]


def test_preset_sizes_grow_and_validate(tmp_path: Path) -> None:
    totals = []
    for preset in ("small", "medium", "large"):
        summary = generate_dataset(
            _config(tmp_path, output_dir=tmp_path / preset, preset=preset, difficulty="easy", cover_scenarios=False, seed=1)
        )
        validate_directory(tmp_path / preset)
        totals.append(summary["counts"]["total"])
    assert totals[0] < totals[1] < totals[2]
    assert totals[2] > 5_000


def test_cli_generate_and_validate(tmp_path: Path) -> None:
    output = tmp_path / "cli"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "eval.generator",
            "generate",
            "--seed",
            "4",
            "--difficulty",
            "medium",
            "--scenarios",
            "6",
            "--output",
            str(output),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert "total=" in completed.stdout
    checked = subprocess.run(
        [sys.executable, "-m", "eval.generator", "validate", "--dataset", str(output)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert checked.returncode == 0, checked.stderr
    assert checked.stdout.startswith("valid ")


def test_invalid_configuration_and_foreign_files(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        make_config(seed=-1, difficulty="easy", output_dir=tmp_path / "bad", preset="small")
    with pytest.raises(ConfigError):
        make_config(seed=1, difficulty="severe", output_dir=tmp_path / "bad", preset="small")
    with pytest.raises(ConfigError):
        make_config(seed=1, difficulty="easy", output_dir=tmp_path / "bad")
    with pytest.raises(ConfigError):
        make_config(seed=1, difficulty="easy", output_dir=tmp_path / "bad", preset="small", scenario_count=4)
    output = tmp_path / "occupied"
    output.mkdir()
    (output / "notes.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(ConfigError):
        generate_dataset(_config(tmp_path, output_dir=output, cover_scenarios=False, preset=None, scenario_count=2, difficulty="easy"))
    assert (output / "notes.txt").read_text(encoding="utf-8") == "keep"
    completed = subprocess.run(
        [sys.executable, "-m", "eval.generator", "generate", "--seed", "1", "--difficulty", "easy", "--output", str(tmp_path / "missing")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 2


def test_generator_package_does_not_reference_the_application() -> None:
    package = ROOT / "eval" / "generator"
    text = "\n".join(path.read_text(encoding="utf-8") for path in package.glob("*.py"))
    assert "fastapi" not in text.lower()
    assert "supabase" not in text.lower()
    assert "sqlalchemy" not in text.lower()


def test_date_window_constant_is_the_documented_boundary() -> None:
    assert DATE_WINDOW_DAYS == 5


def test_manifest_has_no_wall_clock(tmp_path: Path) -> None:
    generate_dataset(_config(tmp_path, cover_scenarios=False, preset=None, scenario_count=2, difficulty="easy"))
    manifest = json.loads((tmp_path / "dataset" / "inputs" / "manifest.json").read_text(encoding="utf-8"))
    assert "generated_at" not in json.dumps(manifest)
