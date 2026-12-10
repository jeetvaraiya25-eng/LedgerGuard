"""Development fixture for cases the matcher leaves open and the integrity gate may authorize.

This is not a holdout. The descriptions do not contain the expected answer as an instruction.
"""

from pathlib import Path

from eval.generator.codec import canonical_bytes, raw_row_hash, sha256_bytes
from eval.generator.spec import CURRENCY, DATE_WINDOW_DAYS, GENERATOR_VERSION, SCHEMA_VERSION, SIGN_CONVENTION

ROOT = Path(__file__).resolve().parent / "ai_value"
ACCOUNT = "SYN-00000001"


def build(path: Path = ROOT) -> None:
    rows = []
    rows.extend(_trio("rec-a001", "rec-a002", "rec-a003", 8000, 8000, "2026-04-01", "Northwind Glass", "INV-9001", "Cash withdrawal posted"))
    rows.extend(
        _trio(
            "rec-b001",
            "rec-b002",
            "rec-b003",
            4000,
            10000,
            "2026-04-02",
            "Harbor Pine Supply",
            "INV-9002",
            "Partial payment toward the open supplier invoice.",
        )
    )
    rows.extend(_trio("rec-c001", "rec-c002", "rec-c003", 3000, 9000, "2026-04-03", "Cinder Route Logistics", "INV-9003", "Cash withdrawal posted"))
    rows.append(_row("bank_statement", "rec-d001", 5000, "2026-04-04", "Lowell Glassworks", "PAY-9004", "debit", "Cash withdrawal posted"))
    rows.append(_row("ledger", "rec-d002", 5000, "2026-04-04", "Lowell Glassworks", "PAY-9004", "credit", "Cash disbursement posted"))
    rows.append(_row("invoice", "rec-d003", 5000, "2026-04-04", "Lowell Glassworks", "INV-9004", "credit", "Supplier invoice received"))
    rows.append(_row("invoice", "rec-d004", 5000, "2026-04-04", "Lowell Glassworks", "INV-9005", "credit", "Supplier invoice received"))
    bank, ledger, invoices = [], [], []
    for row in rows:
        {"bank_statement": bank, "ledger": ledger, "invoice": invoices}[row["source_type"]].append(row)
    partial_ids = ["rec-b001", "rec-b002", "rec-b003"]
    cases = [
        _case("scn-exact", "exact_one_to_one", "matched", None, False, groups=[_group(["rec-a001", "rec-a002", "rec-a003"], "rec-a003", 8000)]),
        _case(
            "scn-explicit-partial",
            "partial_payment",
            "matched",
            None,
            False,
            groups=[_group(partial_ids, "rec-b003", 4000)],
            outstanding_cents=6000,
        ),
        _case(
            "scn-silent-shortfall",
            "amount_discrepancy",
            "exception",
            "amount_discrepancy",
            True,
            groups=[{"allocations": [], "record_ids": ["rec-c001", "rec-c002", "rec-c003"]}],
            discrepancy_cents=6000,
        ),
        _case(
            "scn-ambiguous",
            "ambiguous",
            "needs_review",
            "ambiguous",
            True,
            candidate_record_ids=["rec-d001", "rec-d002", "rec-d003", "rec-d004"],
        ),
    ]
    _write(path, bank, ledger, invoices, cases)


def _trio(bank_id, ledger_id, invoice_id, cash, invoice_amount, day, party, reference, bank_description):
    return [
        _row("bank_statement", bank_id, cash, day, party, reference, "debit", bank_description),
        _row("ledger", ledger_id, cash, day, party, reference, "credit", "Cash disbursement posted"),
        _row("invoice", invoice_id, invoice_amount, day, party, reference, "credit", "Supplier invoice received"),
    ]


def _row(source, record_id, amount, day, party, reference, direction, description):
    body = {
        "account_id": ACCOUNT if source == "bank_statement" else None,
        "amount_cents": amount,
        "booked_on": day,
        "counterparty": party,
        "currency": CURRENCY,
        "description": description,
        "direction": direction,
        "record_id": record_id,
        "reference": reference,
        "source_type": source,
    }
    body["raw_row_hash"] = raw_row_hash(body)
    return body


def _group(record_ids, invoice_id, amount):
    return {
        "allocations": [
            {"amount_cents": amount, "invoice_id": invoice_id, "record_id": record_id} for record_id in record_ids
        ],
        "record_ids": list(record_ids),
    }


def _case(
    scenario_id,
    scenario_type,
    disposition,
    exception_type,
    review_required,
    groups=None,
    candidate_record_ids=None,
    outstanding_cents=0,
    discrepancy_cents=0,
):
    return {
        "candidate_record_ids": candidate_record_ids or [],
        "counted_once_cents": 0,
        "date_gap_days": 0,
        "discrepancy_cents": discrepancy_cents,
        "disposition": disposition,
        "duplicate_record_ids": [],
        "exception_type": exception_type,
        "groups": groups or [],
        "outstanding_cents": outstanding_cents,
        "review_required": review_required,
        "scenario_id": scenario_id,
        "scenario_type": scenario_type,
        "unmatched_record_ids": [],
    }


def _write(path: Path, bank, ledger, invoices, cases) -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "inputs").mkdir(exist_ok=True)
    (path / "labels").mkdir(exist_ok=True)
    documents = {
        "inputs/bank.json": {"records": bank, "schema_version": SCHEMA_VERSION, "source_type": "bank_statement"},
        "inputs/ledger.json": {"records": ledger, "schema_version": SCHEMA_VERSION, "source_type": "ledger"},
        "inputs/invoices.json": {"records": invoices, "schema_version": SCHEMA_VERSION, "source_type": "invoice"},
    }
    labels = {"cases": cases, "date_window_days": DATE_WINDOW_DAYS, "schema_version": SCHEMA_VERSION, "sign_convention": SIGN_CONVENTION}
    written = {name: canonical_bytes(body) for name, body in documents.items()}
    written["labels/labels.json"] = canonical_bytes(labels)
    counts = {
        "bank_statement": len(bank),
        "ledger": len(ledger),
        "invoice": len(invoices),
        "scenarios": len(cases),
        "total": len(bank) + len(ledger) + len(invoices),
    }
    configuration = {
        "cover_scenarios": False,
        "currency": CURRENCY,
        "date_window_days": DATE_WINDOW_DAYS,
        "difficulty": "hard",
        "preset": None,
        "scenario_count": len(cases),
        "sign_convention": SIGN_CONVENTION,
        "split": "development",
    }
    input_hashes = {name: sha256_bytes(written[name]) for name in documents}
    manifest = {
        "configuration": configuration,
        "counts": counts,
        "file_hashes": input_hashes,
        "generator_version": GENERATOR_VERSION,
        "schema_version": SCHEMA_VERSION,
        "seed": 910,
    }
    label_manifest = {
        "configuration": configuration,
        "counts": counts,
        "file_hashes": {**input_hashes, "labels/labels.json": sha256_bytes(written["labels/labels.json"])},
        "generator_version": GENERATOR_VERSION,
        "schema_version": SCHEMA_VERSION,
        "seed": 910,
    }
    written["inputs/manifest.json"] = canonical_bytes(manifest)
    written["labels/manifest.json"] = canonical_bytes(label_manifest)
    for name, payload in written.items():
        target = path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)


if __name__ == "__main__":
    build()
