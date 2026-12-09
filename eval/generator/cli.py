"""Command line for generating and validating synthetic datasets."""

import argparse
import sys
from pathlib import Path

from eval.generator.generate import DIFFICULTIES, PRESETS, SPLITS, ConfigError, generate_dataset, make_config
from eval.generator.validate import DatasetError, validate_directory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.generator", description="Generate or validate a synthetic LedgerGuard dataset.")
    commands = parser.add_subparsers(dest="command", required=True)

    generate = commands.add_parser("generate", help="Write inputs and separate ground-truth labels.")
    generate.add_argument("--seed", type=int, required=True)
    generate.add_argument("--difficulty", choices=DIFFICULTIES, required=True)
    generate.add_argument("--preset", choices=PRESETS)
    generate.add_argument("--scenarios", type=int)
    generate.add_argument("--split", choices=SPLITS, default="development")
    generate.add_argument("--cover-scenarios", action="store_true")
    generate.add_argument("--output", type=Path, required=True)

    validate = commands.add_parser("validate", help="Check a dataset directory.")
    validate.add_argument("--dataset", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            config = make_config(
                seed=args.seed,
                difficulty=args.difficulty,
                output_dir=args.output,
                preset=args.preset,
                scenario_count=args.scenarios,
                split=args.split,
                cover_scenarios=args.cover_scenarios,
            )
            summary = generate_dataset(config)
            counts = summary["counts"]
            print(
                f"bank_statement={counts['bank_statement']} ledger={counts['ledger']} "
                f"invoice={counts['invoice']} total={counts['total']} scenarios={counts['scenarios']}"
            )
            print(f"output={summary['output']}")
            return 0
        documents = validate_directory(args.dataset)
        counts = documents["inputs/manifest.json"]["counts"]
        print(
            f"valid bank_statement={counts['bank_statement']} ledger={counts['ledger']} "
            f"invoice={counts['invoice']} total={counts['total']} scenarios={counts['scenarios']}"
        )
        return 0
    except (ConfigError, DatasetError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
