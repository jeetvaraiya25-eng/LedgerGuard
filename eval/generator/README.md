# Dataset generator

This package builds synthetic bank, ledger, and invoice records and a separate ground-truth file. It uses the Python standard library only. It does not import FastAPI, Supabase, SQLAlchemy, or an AI client.

The full schema, sign convention, scenario list, difficulty weights, and integrity rules are in [docs/datasets.md](../../docs/datasets.md). The records are fictional. They are not a bank-file format and they are not a reconciliation accuracy result.

## Commands

From the repository root:

```bash
backend/.venv/bin/python -m eval.generator generate \
  --preset small \
  --difficulty hard \
  --seed 7 \
  --split development \
  --cover-scenarios \
  --output eval/datasets/v1
```

```bash
backend/.venv/bin/python -m eval.generator validate --dataset eval/datasets/v1
```

```bash
backend/.venv/bin/python -m pytest eval/generator
```

`--preset` is `small` (about 100 records), `medium` (about 1,000), or `large` (about 10,000). `--scenarios N` sets the draw count instead. Do not pass both. `--difficulty` is `easy`, `medium`, or `hard`. `--seed` is a non-negative integer. `--split` is `development` or `holdout`. `--cover-scenarios` writes one of every scenario type before the remaining draws.

Generation refuses to run if the output directory contains a file other than the six files it owns. It replaces those files through a temporary name. Validation failures exit 2.

Holdout datasets are for a final evaluation. Write them outside this repository, and do not use them to tune a future matcher. Medium and large outputs are generated on demand and are not committed.

`labels/` is not an access-control boundary. A future matcher should be given `inputs/` only.
