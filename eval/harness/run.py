"""Run an adapter on inputs, then grade. Labels are opened only for grading."""

import time
from pathlib import Path
from typing import Any

from eval.generator.codec import canonical_bytes
from eval.generator.spec import ALLOWED_FILES
from eval.harness.adapters import ADAPTERS, build_adapter
from eval.harness.grade import grade_dataset
from eval.harness.load import dataset_identity, load_adapter_request
from eval.harness.report import build_report, render_markdown, report_bytes
from eval.harness.spec import EVALUATION_SCHEMA_VERSION, HARNESS_VERSION, PREDICTION_SCHEMA_VERSION

GRADE_FILES = frozenset({"results.json", "report.md"})
RUN_FILES = GRADE_FILES | {"predictions.json"}


class HarnessError(ValueError):
    """The harness could not read or write the requested paths."""


def run_adapter(dataset_dir: Path, adapter_name: str, output_dir: Path) -> dict[str, Any]:
    if adapter_name not in ADAPTERS:
        raise HarnessError("Adapter must be exact or abstain.")
    request = load_adapter_request(dataset_dir)
    adapter = build_adapter(adapter_name)
    started = time.perf_counter()
    predictions = adapter.reconcile(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    predictions["processing"]["duration_ms"] = elapsed_ms
    report = grade_predictions(dataset_dir, predictions)
    _write_run(output_dir, predictions, report)
    return report


def grade_predictions(dataset_dir: Path, predictions: dict[str, Any]) -> dict[str, Any]:
    graded = grade_dataset(dataset_dir, predictions)
    return build_report(
        graded,
        dataset=dataset_identity(dataset_dir),
        evaluation_config={
            "dataset_schema_reused": True,
            "evaluation_schema_version": EVALUATION_SCHEMA_VERSION,
            "harness_version": HARNESS_VERSION,
            "prediction_schema_version": PREDICTION_SCHEMA_VERSION,
        },
    )


def grade_file(dataset_dir: Path, predictions_path: Path, output_dir: Path) -> dict[str, Any]:
    import json

    try:
        predictions = json.loads(predictions_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HarnessError("Prediction file is not JSON.") from exc
    report = grade_predictions(dataset_dir, predictions)
    _write_grade(output_dir, report)
    return report


def _write_run(output_dir: Path, predictions: dict[str, Any], report: dict[str, Any]) -> None:
    _refuse(output_dir, RUN_FILES)
    output_dir.mkdir(parents=True, exist_ok=True)
    _replace(output_dir / "predictions.json", canonical_bytes(predictions))
    _replace(output_dir / "results.json", report_bytes(report))
    _replace(output_dir / "report.md", render_markdown(report).encode("utf-8"))


def _write_grade(output_dir: Path, report: dict[str, Any]) -> None:
    _refuse(output_dir, GRADE_FILES)
    output_dir.mkdir(parents=True, exist_ok=True)
    _replace(output_dir / "results.json", report_bytes(report))
    _replace(output_dir / "report.md", render_markdown(report).encode("utf-8"))


def _refuse(output: Path, allowed: frozenset[str]) -> None:
    if not output.exists():
        return
    if not output.is_dir():
        raise HarnessError("Output path exists and is not a directory.")
    foreign = sorted(
        item.relative_to(output).as_posix()
        for item in output.rglob("*")
        if item.is_file() and item.relative_to(output).as_posix() not in allowed and item.relative_to(output).as_posix() not in ALLOWED_FILES
    )
    if foreign:
        raise HarnessError("Refusing to write because the output contains files this harness does not own: " + ", ".join(foreign))


def _replace(path: Path, payload: bytes) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)
