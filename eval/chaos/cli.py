"""Chaos experiment commands. Faults stay inside this process."""

import argparse
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = _ROOT / "backend"
for _path in (_ROOT, _BACKEND):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from eval.chaos.runner import SCENARIOS, run_scenario

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = ROOT / "eval" / "fixtures" / "ai_value"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.chaos")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List scenario names.")
    run = commands.add_parser("run", help="Run one fake-provider scenario.")
    run.add_argument("--scenario", required=True, choices=SCENARIOS)
    run.add_argument("--seed", type=int, default=7)
    run.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    suite = commands.add_parser("suite", help="Run every fake-provider scenario.")
    suite.add_argument("--seed", type=int, default=7)
    suite.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args(argv)
    if args.command == "list":
        for name in SCENARIOS:
            print(name)
        return 0
    names = SCENARIOS if args.command == "suite" else (args.scenario,)
    failed = 0
    with tempfile.TemporaryDirectory(prefix="ledgerguard-chaos-") as directory:
        for name in names:
            result = run_scenario(name, args.dataset, args.seed, Path(directory))
            print(_line(result))
            if result["wrongful_auto"] or result["unaccounted"] or result["integrity_violations"]:
                failed += 1
            if result["scenario"] == "checkpoint_corruption" and result["status"] != "rejected":
                failed += 1
    return 1 if failed else 0


def _line(result: dict) -> str:
    return (
        f"scenario={result['scenario']} status={result['status']} mode={result.get('mode', '')} "
        f"scenario_accuracy={result.get('scenario_accuracy', '')} wrongful_auto={result['wrongful_auto']} "
        f"integrity_violations={result['integrity_violations']} unaccounted={result['unaccounted']} "
        f"coverage={result.get('coverage', '')} retries={result.get('retries', 0)} "
        f"failovers={result.get('failovers', 0)} duplicate_ids={result.get('duplicate_ids', 0)} "
        f"injected_delay_s={result.get('injected_delay_s', 0)} "
        f"elapsed_ms={result['elapsed_ms']} fake_provider={str(result['fake_provider']).lower()}"
    )


if __name__ == "__main__":
    raise SystemExit(main())
