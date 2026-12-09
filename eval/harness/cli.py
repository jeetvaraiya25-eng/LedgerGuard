"""Command line for grading predictions and running reference adapters."""

import argparse
import sys
from pathlib import Path

from eval.generator.validate import DatasetError
from eval.harness.adapters import ADAPTERS
from eval.harness.run import HarnessError, grade_file, run_adapter
from eval.harness.schema import PredictionError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.harness", description="Grade LedgerGuard reconciliation predictions.")
    commands = parser.add_subparsers(dest="command", required=True)

    grade = commands.add_parser("grade", help="Grade a prediction file against a dataset.")
    grade.add_argument("--dataset", type=Path, required=True)
    grade.add_argument("--predictions", type=Path, required=True)
    grade.add_argument("--output", type=Path, required=True)

    run = commands.add_parser("run", help="Run a reference adapter on dataset inputs, then grade it.")
    run.add_argument("--dataset", type=Path, required=True)
    run.add_argument("--adapter", choices=tuple(ADAPTERS), required=True)
    run.add_argument("--output", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "grade":
            report = grade_file(args.dataset, args.predictions, args.output)
        else:
            report = run_adapter(args.dataset, args.adapter, args.output)
    except (HarnessError, PredictionError, DatasetError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    metrics = report["metrics"]
    scenario = metrics["scenario_accuracy"]
    safety = report["safety"]["wrongful_auto_resolution_of_all"]
    print(
        f"scenario_accuracy={scenario['numerator']}/{scenario['denominator']} "
        f"wrongful_auto_of_all={safety['numerator']}/{safety['denominator']} "
        f"benchmark_eligible={str(report['benchmark_eligible']).lower()}"
    )
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
