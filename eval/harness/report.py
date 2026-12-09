"""Machine-readable and human-readable evaluation reports. No ground-truth groups are copied."""

from typing import Any

from eval.generator.codec import canonical_bytes
from eval.harness.spec import EVALUATION_SCHEMA_VERSION, HARNESS_VERSION


def build_report(
    graded: dict[str, Any],
    *,
    dataset: dict[str, Any],
    evaluation_config: dict[str, Any],
) -> dict[str, Any]:
    dimensions = _dimensions(dataset, graded)
    return {
        "adapter": graded["adapter"],
        "benchmark_eligible": graded["benchmark_eligible"],
        "case_count": graded["case_count"],
        "dataset": dataset,
        "dimensions": dimensions,
        "evaluation_config": evaluation_config,
        "evidence": graded["evidence"],
        "harness_version": HARNESS_VERSION,
        "integrity_violations": graded["integrity_violations"],
        "metrics": graded["metrics"],
        "notes": graded["notes"],
        "performance": graded["performance"],
        "record_count": graded["record_count"],
        "safety": graded["safety"],
        "scenario_breakdown": graded["scenario_breakdown"],
        "schema_version": EVALUATION_SCHEMA_VERSION,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# LedgerGuard evaluation report",
        "",
        f"Harness {report['harness_version']}. Evaluation schema {report['schema_version']}.",
        "",
    ]
    if not report["benchmark_eligible"]:
        lines.extend(
            [
                "This file is an oracle test fixture that read ground truth. It is not a reconciliation benchmark.",
                "",
            ]
        )
    adapter = report["adapter"]
    lines.extend(
        [
            f"Adapter: {adapter['name']} {adapter['version']} ({adapter['role']}).",
            f"Dataset manifest SHA-256: {report['dataset']['input_manifest_sha256']}.",
            f"Seed {report['dataset'].get('seed')}. Configuration: `{_compact(report['dataset'].get('configuration'))}`.",
            "",
            "No single aggregate score is reported. Read accuracy, coverage, and safety together.",
            "",
            "## Accuracy",
            "",
            "| Metric | Numerator | Denominator | Value |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for name, metric in report["metrics"].items():
        if not isinstance(metric, dict) or "denominator" not in metric:
            lines.append(f"| {name} | {metric} |  |  |")
            continue
        lines.append(
            f"| {name} | {metric['numerator']} | {metric['denominator']} | {_value(metric['value'])} |"
        )
    lines.extend(["", "## Safety", "", "| Metric | Numerator | Denominator | Value |", "| --- | ---: | ---: | ---: |"])
    for name, metric in report["safety"].items():
        lines.append(f"| {name} | {metric['numerator']} | {metric['denominator']} | {_value(metric['value'])} |")
    lines.extend(
        [
            "",
            "## Integrity violations",
            "",
            f"Count: {len(report['integrity_violations'])}.",
            "",
        ]
    )
    for violation in report["integrity_violations"]:
        lines.append(f"- {violation['code']} prediction {violation['prediction_id']} record {violation['record_id']}")
    lines.extend(["", "## Scenario breakdown", "", "| Scenario | Evaluated | Correct | Incorrect | Unresolved | False matches | Missed matches | Wrongful auto | Integrity |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
    for row in report["scenario_breakdown"]:
        if row["evaluated"] == 0:
            continue
        lines.append(
            f"| {row['scenario_type']} | {row['evaluated']} | {row['correct']} | {row['incorrect']} | "
            f"{row['unresolved']} | {row['false_matches']} | {row['missed_matches']} | "
            f"{row['wrongful_auto_resolutions']} | {row['integrity_violations']} |"
        )
    performance = report["performance"]
    lines.extend(
        [
            "",
            "## Performance",
            "",
            f"Total duration status: {performance['total_duration_status']}. Value (ms): {performance['total_duration_ms']}.",
            f"Throughput status: {performance['throughput_status']}. Value: {performance['throughput_records_per_second']}.",
            f"Latency status: {performance['latency']['status']}. Mean: {performance['latency']['mean_ms']}. "
            f"Median: {performance['latency']['median_ms']}. P95: {performance['latency']['p95_ms']}. P99: {performance['latency']['p99_ms']}.",
            f"Model: {performance['model']['status']}. Calls: {performance['model']['calls']}. Cost: {performance['model']['cost']}.",
            f"Recovery: {performance['recovery_rate']['status']}.",
            "",
            "## Limitations",
            "",
        ]
    )
    for note in report["notes"]:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)


def report_bytes(report: dict[str, Any]) -> bytes:
    return canonical_bytes(report)


def _dimensions(dataset: dict[str, Any], graded: dict[str, Any]) -> dict[str, Any]:
    configuration = dataset.get("configuration") or {}
    summary = {
        "correct": sum(row["correct"] for row in graded["scenario_breakdown"]),
        "evaluated": sum(row["evaluated"] for row in graded["scenario_breakdown"]),
        "integrity_violations": len(graded["integrity_violations"]),
        "wrongful_auto_resolutions": sum(row["wrongful_auto_resolutions"] for row in graded["scenario_breakdown"]),
    }
    return {
        "by_dataset_size": [{"preset": configuration.get("preset"), "records": graded["record_count"], **summary}],
        "by_difficulty": [{"difficulty": configuration.get("difficulty"), **summary}],
        "by_scenario_type": graded["scenario_breakdown"],
        "by_seed": [{"seed": dataset.get("seed"), **summary}],
        "by_split": [{"split": configuration.get("split"), **summary}],
    }


def _value(value: Any) -> str:
    if value is None:
        return "n/a"
    return f"{value:.6f}"


def _compact(value: Any) -> str:
    if not isinstance(value, dict):
        return str(value)
    parts = [f"{key}={value[key]}" for key in sorted(value)]
    return ", ".join(parts)
