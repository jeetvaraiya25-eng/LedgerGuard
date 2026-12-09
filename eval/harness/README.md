# Evaluation harness

Grade reconciliation predictions against a Phase 6 dataset. The package uses the Python standard library and the dataset validator. It does not import FastAPI, Supabase, SQLAlchemy, or a model client.

Metric definitions, the prediction schema, and the fair-comparison rules are in [docs/evaluation.md](../../docs/evaluation.md).

## Commands

From the repository root:

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter exact \
  --output /tmp/ledgerguard-exact
```

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter abstain \
  --output /tmp/ledgerguard-abstain
```

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter deterministic \
  --output /tmp/ledgerguard-deterministic
```

```bash
backend/.venv/bin/python -m eval.harness grade \
  --dataset eval/datasets/v1 \
  --predictions /tmp/ledgerguard-exact/predictions.json \
  --output /tmp/ledgerguard-grade
```

```bash
backend/.venv/bin/python -m pytest eval/harness
```

`exact` links a bank row, a ledger row, and an invoice only when the amount, currency, date, counterparty, reference, and cash direction all agree and no second candidate shares that key. Everything else is escalated. `abstain` escalates every record and links nothing. `deterministic` calls the in-memory matcher in `backend/app/matching/` and still receives no labels. Its measurements are in [docs/matching.md](../../docs/matching.md). `single_agent` and `multi_agent` investigate only the unresolved cases. They call Gemini when `GEMINI_API_KEY` is set and otherwise keep the deterministic decisions. See [docs/agents.md](../../docs/agents.md).

Adapters receive input records only. The grader opens `labels/` after the prediction exists. That order is not an access-control boundary. An oracle fixture inside the tests reads labels to check the math and is not a benchmark.

The harness writes only `predictions.json`, `results.json`, and `report.md`, and it refuses to touch any other file in the output directory. There is no single aggregate score.
