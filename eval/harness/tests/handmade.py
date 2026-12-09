"""Tiny valid datasets with amounts chosen by hand. Not a generator sample."""

from pathlib import Path
from typing import Any

from eval.generator.codec import canonical_bytes, raw_row_hash, sha256_bytes
from eval.generator.spec import (
    CURRENCY,
    DATE_WINDOW_DAYS,
    GENERATOR_VERSION,
    SCHEMA_VERSION,
    SIGN_CONVENTION,
    SOURCE_BANK,
    SOURCE_INVOICE,
    SOURCE_LEDGER,
)

ACCOUNT = "SYN-00000001"


def write_core(path: Path) -> dict[str, Any]:
    """Exact 10000, partial 4000 of 10000, ambiguous 5000 with no chosen invoice."""
    bank, ledger, invoices = [], [], []
    exact = _trio(
        "rec-1001",
        "rec-1002",
        "rec-1003",
        10000,
        "2026-02-01",
        "Harbor Pine Supply",
        "INV-10001",
        payable=True,
    )
    partial_rows = _trio(
        "rec-2001",
        "rec-2002",
        "rec-2003",
        4000,
        "2026-02-02",
        "Cinder Route Logistics",
        "INV-10002",
        payable=True,
        invoice_amount=10000,
    )
    ambiguous = [
        _row(SOURCE_BANK, "rec-3001", 5000, "2026-02-03", "Lowell Glassworks", "PAY-10003", "debit"),
        _row(SOURCE_LEDGER, "rec-3002", 5000, "2026-02-03", "Lowell Glassworks", "PAY-10003", "credit"),
        _row(SOURCE_INVOICE, "rec-3003", 5000, "2026-02-03", "Lowell Glassworks", "INV-10004", "credit"),
        _row(SOURCE_INVOICE, "rec-3004", 5000, "2026-02-03", "Lowell Glassworks", "INV-10005", "credit"),
    ]
    _extend(bank, ledger, invoices, exact + partial_rows + ambiguous)
    cases = [
        _case(
            "scn-exact",
            "exact_one_to_one",
            "matched",
            None,
            False,
            groups=[_group("grp-exact", exact, "rec-1003")],
        ),
        _case(
            "scn-partial",
            "partial_payment",
            "matched",
            None,
            False,
            groups=[_group("grp-partial", partial_rows, "rec-2003", amount=4000)],
            outstanding_cents=6000,
        ),
        _case(
            "scn-ambiguous",
            "ambiguous",
            "needs_review",
            "ambiguous",
            True,
            candidate_record_ids=["rec-3001", "rec-3002", "rec-3003", "rec-3004"],
        ),
    ]
    _finish(path, bank, ledger, invoices, cases, seed=11, scenario_count=3)
    return {"allocations": 6, "links": 6, "records": 10, "cases": 3}


def write_duplicate(path: Path) -> None:
    original = _trio("rec-4001", "rec-4002", "rec-4003", 5000, "2026-02-04", "Brindle Paper Co", "INV-10006", payable=True)
    copy = dict(original[0])
    copy["record_id"] = "rec-4004"
    copy["raw_row_hash"] = raw_row_hash(copy)
    rows = original + [copy]
    bank, ledger, invoices = [], [], []
    _extend(bank, ledger, invoices, rows)
    group_rows = rows
    _finish(
        path,
        bank,
        ledger,
        invoices,
        [
            _case(
                "scn-dup",
                "duplicate_bank",
                "exception",
                "duplicate_bank",
                True,
                groups=[
                    {
                        "allocations": [
                            {"amount_cents": 5000, "invoice_id": "rec-4003", "record_id": "rec-4002"},
                            {"amount_cents": 5000, "invoice_id": "rec-4003", "record_id": "rec-4003"},
                        ],
                        "group_id": "grp-dup",
                        "record_ids": [record["record_id"] for record in group_rows],
                    }
                ],
                duplicate_record_ids=["rec-4001", "rec-4004"],
                counted_once_cents=5000,
            )
        ],
        seed=12,
        scenario_count=1,
    )


def write_split(path: Path) -> None:
    parts = (1000, 2000, 3000)
    rows = []
    for index, part in enumerate(parts):
        day = f"2026-02-{10 + index:02d}"
        rows.append(_row(SOURCE_BANK, f"rec-5{index}1", part, day, "Sable Orchard Goods", "INV-10007", "debit"))
        rows.append(_row(SOURCE_LEDGER, f"rec-5{index}2", part, day, "Sable Orchard Goods", "INV-10007", "credit"))
    rows.append(_row(SOURCE_INVOICE, "rec-5703", 6000, "2026-02-10", "Sable Orchard Goods", "INV-10007", "credit"))
    bank, ledger, invoices = [], [], []
    _extend(bank, ledger, invoices, rows)
    allocations = [
        {"amount_cents": record["amount_cents"], "invoice_id": "rec-5703", "record_id": record["record_id"]}
        for record in rows
    ]
    _finish(
        path,
        bank,
        ledger,
        invoices,
        [
            _case(
                "scn-split",
                "split_payment",
                "matched",
                None,
                False,
                groups=[{"allocations": allocations, "group_id": "grp-split", "record_ids": [record["record_id"] for record in rows]}],
            )
        ],
        seed=13,
        scenario_count=1,
    )


def write_batch(path: Path) -> None:
    parts = (1000, 2500, 1500)
    rows = [
        _row(SOURCE_BANK, "rec-6001", 5000, "2026-02-20", "Quinlan Field Instruments", "INV-10008", "debit"),
        _row(SOURCE_LEDGER, "rec-6002", 5000, "2026-02-20", "Quinlan Field Instruments", "INV-10008", "credit"),
    ]
    invoice_ids = []
    for index, part in enumerate(parts):
        invoice_id = f"rec-61{index}"
        invoice_ids.append(invoice_id)
        rows.append(_row(SOURCE_INVOICE, invoice_id, part, "2026-02-20", "Quinlan Field Instruments", f"INV-1100{index}", "credit"))
    bank, ledger, invoices = [], [], []
    _extend(bank, ledger, invoices, rows)
    allocations = []
    for invoice_id, part in zip(invoice_ids, parts, strict=True):
        allocations.append({"amount_cents": part, "invoice_id": invoice_id, "record_id": "rec-6001"})
        allocations.append({"amount_cents": part, "invoice_id": invoice_id, "record_id": "rec-6002"})
        allocations.append({"amount_cents": part, "invoice_id": invoice_id, "record_id": invoice_id})
    _finish(
        path,
        bank,
        ledger,
        invoices,
        [
            _case(
                "scn-batch",
                "batched_payment",
                "matched",
                None,
                False,
                groups=[{"allocations": allocations, "group_id": "grp-batch", "record_ids": [record["record_id"] for record in rows]}],
            )
        ],
        seed=14,
        scenario_count=1,
    )


def write_amount_gap(path: Path) -> None:
    rows = _trio("rec-7001", "rec-7002", "rec-7003", 5000, "2026-03-01", "Westmere Tinware", "INV-10009", payable=True, invoice_amount=5800)
    bank, ledger, invoices = [], [], []
    _extend(bank, ledger, invoices, rows)
    _finish(
        path,
        bank,
        ledger,
        invoices,
        [
            _case(
                "scn-gap",
                "amount_discrepancy",
                "exception",
                "amount_discrepancy",
                True,
                groups=[{"allocations": [], "group_id": "grp-gap", "record_ids": ["rec-7001", "rec-7002", "rec-7003"]}],
                discrepancy_cents=800,
            )
        ],
        seed=15,
        scenario_count=1,
    )


def write_missing_bank(path: Path) -> None:
    rows = [
        _row(SOURCE_LEDGER, "rec-8002", 2500, "2026-03-02", "Pellham Dry Goods", "INV-10010", "credit"),
        _row(SOURCE_INVOICE, "rec-8003", 2500, "2026-03-02", "Pellham Dry Goods", "INV-10010", "credit"),
    ]
    _finish(
        path,
        [],
        [rows[0]],
        [rows[1]],
        [
            _case(
                "scn-missing",
                "missing_bank",
                "exception",
                "missing_bank",
                True,
                groups=[{"allocations": [], "group_id": "grp-missing", "record_ids": ["rec-8002", "rec-8003"]}],
            )
        ],
        seed=16,
        scenario_count=1,
    )


def write_conflicting(path: Path) -> None:
    rows = [
        _row(SOURCE_BANK, "rec-9001", 5000, "2026-03-03", "Dunwick Woolens", "INV-10012", "debit"),
        _row(SOURCE_LEDGER, "rec-9002", 5000, "2026-03-03", "Dunwick Woolens", "INV-10011", "credit"),
        _row(SOURCE_INVOICE, "rec-9003", 5000, "2026-03-03", "Dunwick Woolens", "INV-10011", "credit"),
        _row(SOURCE_INVOICE, "rec-9004", 8200, "2026-03-03", "Dunwick Woolens", "INV-10012", "credit"),
    ]
    bank, ledger, invoices = [], [], []
    _extend(bank, ledger, invoices, rows)
    _finish(
        path,
        bank,
        ledger,
        invoices,
        [
            _case(
                "scn-conflict",
                "conflicting_evidence",
                "needs_review",
                "conflicting_evidence",
                True,
                candidate_record_ids=["rec-9001", "rec-9002", "rec-9003", "rec-9004"],
                discrepancy_cents=3200,
            )
        ],
        seed=17,
        scenario_count=1,
    )


def write_unmatched(path: Path) -> None:
    rows = [
        _row(SOURCE_BANK, "rec-9101", 1100, "2026-03-04", "Ashford Kiln Studio", "INV-10013", "debit"),
        _row(SOURCE_LEDGER, "rec-9102", 2200, "2026-03-05", "Redcliff Canvas", "INV-10014", "credit"),
        _row(SOURCE_INVOICE, "rec-9103", 3300, "2026-03-06", "Mossglen Nurseries", "INV-10015", "credit"),
    ]
    bank, ledger, invoices = [], [], []
    _extend(bank, ledger, invoices, rows)
    _finish(
        path,
        bank,
        ledger,
        invoices,
        [
            _case(
                "scn-unmatched",
                "unmatched",
                "exception",
                "unmatched",
                False,
                unmatched_record_ids=["rec-9101", "rec-9102", "rec-9103"],
            )
        ],
        seed=18,
        scenario_count=1,
    )


def oracle_from_directory(dataset_dir: Path) -> dict[str, Any]:
    """Test fixture only. This reads labels and must never be reported as a benchmark."""
    import json

    labels = json.loads((dataset_dir / "labels" / "labels.json").read_text(encoding="utf-8"))
    predictions = []
    for index, case in enumerate(labels["cases"], start=1):
        record_ids = []
        for group in case["groups"]:
            record_ids.extend(group["record_ids"])
        record_ids.extend(case["candidate_record_ids"])
        record_ids.extend(case["unmatched_record_ids"])
        record_ids.extend(case["duplicate_record_ids"])
        record_ids = list(dict.fromkeys(record_ids))
        review = case["review_required"]
        failed = False
        predictions.append(
            {
                "auto_resolved": not review and not failed and case["disposition"] != "needs_review",
                "candidate_record_ids": list(case["candidate_record_ids"]),
                "confidence": None,
                "counted_once_cents": case["counted_once_cents"],
                "discrepancy_cents": case["discrepancy_cents"],
                "disposition": case["disposition"],
                "duplicate_record_ids": list(case["duplicate_record_ids"]),
                "evidence": [],
                "exception_type": case["exception_type"],
                "explanation": None,
                "groups": [
                    {
                        "allocations": [dict(item) for item in group["allocations"]],
                        "record_ids": list(group["record_ids"]),
                    }
                    for group in case["groups"]
                ],
                "lifecycle": "escalated" if review else "resolved",
                "outstanding_cents": case["outstanding_cents"],
                "prediction_id": f"prd-oracle-{index:06d}",
                "processing": {"duration_ms": None, "mode": "oracle_fixture", "status": "completed"},
                "record_ids": record_ids,
                "review_required": review,
                "unmatched_record_ids": list(case["unmatched_record_ids"]),
            }
        )
    return {
        "adapter": {"name": "oracle-fixture", "role": "oracle_fixture", "version": "test"},
        "predictions": predictions,
        "processing": {
            "duration_ms": 1.0,
            "failed_count": 0,
            "fallbacks": 0,
            "mode": "oracle_fixture",
            "model": None,
            "retries": 0,
            "status": "completed",
            "timeouts": 0,
        },
        "schema_version": 1,
    }


def _trio(bank_id, ledger_id, invoice_id, amount, day, party, reference, payable, invoice_amount=None):
    invoice_direction = "credit" if payable else "debit"
    bank_direction = "debit" if payable else "credit"
    ledger_direction = "credit" if payable else "debit"
    return [
        _row(SOURCE_BANK, bank_id, amount, day, party, reference, bank_direction),
        _row(SOURCE_LEDGER, ledger_id, amount, day, party, reference, ledger_direction),
        _row(SOURCE_INVOICE, invoice_id, invoice_amount or amount, day, party, reference, invoice_direction),
    ]


def _row(source, record_id, amount, day, party, reference, direction):
    description = {
        (SOURCE_BANK, "debit"): "Cash withdrawal posted",
        (SOURCE_BANK, "credit"): "Cash deposit posted",
        (SOURCE_LEDGER, "debit"): "Cash receipt posted",
        (SOURCE_LEDGER, "credit"): "Cash disbursement posted",
        (SOURCE_INVOICE, "debit"): "Customer invoice issued",
        (SOURCE_INVOICE, "credit"): "Supplier invoice received",
    }[(source, direction)]
    body = {
        "account_id": ACCOUNT if source == SOURCE_BANK else None,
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


def _group(group_id, rows, invoice_id, amount=None):
    return {
        "allocations": [
            {
                "amount_cents": amount if amount is not None else record["amount_cents"],
                "invoice_id": invoice_id,
                "record_id": record["record_id"],
            }
            for record in rows
        ],
        "group_id": group_id,
        "record_ids": [record["record_id"] for record in rows],
    }


def _case(
    scenario_id,
    scenario_type,
    disposition,
    exception_type,
    review_required,
    groups=None,
    candidate_record_ids=None,
    unmatched_record_ids=None,
    duplicate_record_ids=None,
    outstanding_cents=0,
    discrepancy_cents=0,
    counted_once_cents=0,
):
    return {
        "candidate_record_ids": candidate_record_ids or [],
        "counted_once_cents": counted_once_cents,
        "date_gap_days": 0,
        "discrepancy_cents": discrepancy_cents,
        "disposition": disposition,
        "duplicate_record_ids": duplicate_record_ids or [],
        "exception_type": exception_type,
        "groups": groups or [],
        "outstanding_cents": outstanding_cents,
        "review_required": review_required,
        "scenario_id": scenario_id,
        "scenario_type": scenario_type,
        "unmatched_record_ids": unmatched_record_ids or [],
    }


def _extend(bank, ledger, invoices, rows):
    for record in rows:
        if record["source_type"] == SOURCE_BANK:
            bank.append(record)
        elif record["source_type"] == SOURCE_LEDGER:
            ledger.append(record)
        else:
            invoices.append(record)


def _finish(path: Path, bank, ledger, invoices, cases, seed: int, scenario_count: int) -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "inputs").mkdir(exist_ok=True)
    (path / "labels").mkdir(exist_ok=True)
    documents = {
        "inputs/bank.json": {"records": bank, "schema_version": SCHEMA_VERSION, "source_type": SOURCE_BANK},
        "inputs/ledger.json": {"records": ledger, "schema_version": SCHEMA_VERSION, "source_type": SOURCE_LEDGER},
        "inputs/invoices.json": {"records": invoices, "schema_version": SCHEMA_VERSION, "source_type": SOURCE_INVOICE},
    }
    labels = {
        "cases": cases,
        "date_window_days": DATE_WINDOW_DAYS,
        "schema_version": SCHEMA_VERSION,
        "sign_convention": SIGN_CONVENTION,
    }
    written = {name: canonical_bytes(body) for name, body in documents.items()}
    written["labels/labels.json"] = canonical_bytes(labels)
    counts = {
        SOURCE_BANK: len(bank),
        SOURCE_LEDGER: len(ledger),
        SOURCE_INVOICE: len(invoices),
        "scenarios": len(cases),
        "total": len(bank) + len(ledger) + len(invoices),
    }
    configuration = {
        "cover_scenarios": False,
        "currency": CURRENCY,
        "date_window_days": DATE_WINDOW_DAYS,
        "difficulty": "hard",
        "preset": None,
        "scenario_count": scenario_count,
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
        "seed": seed,
    }
    label_manifest = {
        "configuration": configuration,
        "counts": counts,
        "file_hashes": {**input_hashes, "labels/labels.json": sha256_bytes(written["labels/labels.json"])},
        "generator_version": GENERATOR_VERSION,
        "schema_version": SCHEMA_VERSION,
        "seed": seed,
    }
    written["inputs/manifest.json"] = canonical_bytes(manifest)
    written["labels/manifest.json"] = canonical_bytes(label_manifest)
    for name, payload in written.items():
        (path / name).write_bytes(payload)
