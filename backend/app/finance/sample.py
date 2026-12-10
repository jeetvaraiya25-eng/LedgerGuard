"""Synthetic datasets for a workspace. Ground-truth labels are never returned."""

import sys
from pathlib import Path
from typing import Any

from app.matching.validate import raw_row_hash

_ROOT = Path(__file__).resolve().parents[3]


def demo_records() -> list[dict[str, Any]]:
    """Six synthetic rows: one exact settlement and one shortfall that needs review."""
    rows = [
        _row("bank_statement", "demo-bank-100", 5000, "debit", "INV-100", "Supplier payment", "SYN-100"),
        _row("ledger", "demo-ledger-100", 5000, "credit", "INV-100", "Supplier payment", None),
        _row("invoice", "demo-invoice-100", 5000, "credit", "INV-100", "Supplier invoice", None),
        _row("bank_statement", "demo-bank-200", 4000, "debit", "INV-200", "Cash received for the open invoice", "SYN-100"),
        _row("ledger", "demo-ledger-200", 4000, "credit", "INV-200", "Cash received for the open invoice", None),
        _row("invoice", "demo-invoice-200", 10000, "credit", "INV-200", "Open supplier invoice", None),
    ]
    return rows


def preset_records(preset: str, seed: int) -> tuple[list[dict[str, Any]], int]:
    """Build development inputs with the existing generator and drop the labels."""
    if preset not in {"small", "medium"}:
        raise ValueError("preset")
    if type(seed) is not int or seed < 0 or seed > 1_000_000:
        raise ValueError("seed")
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from eval.generator.build import build_dataset_documents
    from eval.generator.generate import make_config

    config = make_config(seed=seed, difficulty="easy", output_dir=Path("/tmp"), preset=preset, split="development")
    documents = build_dataset_documents(config)
    inputs = documents["inputs"]
    documents.pop("labels", None)
    records: list[dict[str, Any]] = []
    for source in ("bank_statement", "ledger", "invoice"):
        for row in inputs[source]["records"]:
            copied = dict(row)
            copied["source_type"] = source
            if source != "bank_statement":
                copied["account_id"] = None
            copied["raw_row_hash"] = raw_row_hash(copied)
            records.append(copied)
    return records, len(records)


def _row(
    source: str,
    record_id: str,
    amount: int,
    direction: str,
    reference: str,
    description: str,
    account_id: str | None,
) -> dict[str, Any]:
    row = {
        "account_id": account_id,
        "amount_cents": amount,
        "booked_on": "2026-03-01",
        "counterparty": "Northwind Supplies",
        "currency": "USD",
        "description": description,
        "direction": direction,
        "record_id": record_id,
        "reference": reference,
        "source_type": source,
    }
    row["raw_row_hash"] = raw_row_hash(row)
    return row
