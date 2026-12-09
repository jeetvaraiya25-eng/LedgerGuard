"""Conservative exact-match baseline.

A bank row, a ledger row, and an invoice are linked only when amount, currency,
date, counterparty, reference, and cash direction all agree, and no second
candidate shares that key. Every other record is escalated. This is not the
production matcher.
"""

from collections import defaultdict
from typing import Any

from eval.generator.spec import CREDIT, DEBIT, SOURCE_BANK, SOURCE_INVOICE, SOURCE_LEDGER
from eval.harness.adapters.base import AdapterRequest, escalation, item_processing, run_processing

ADAPTER_NAME = "exact"
ADAPTER_VERSION = "1.0.0"


class ExactMatchAdapter:
    name = ADAPTER_NAME
    version = ADAPTER_VERSION

    def reconcile(self, request: AdapterRequest) -> dict[str, Any]:
        records = []
        for source in (SOURCE_BANK, SOURCE_LEDGER, SOURCE_INVOICE):
            records.extend(request.records[source])
        records.sort(key=lambda record: record["record_id"])
        buckets: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
        for record in records:
            key = (
                record["amount_cents"],
                record["currency"],
                record["booked_on"],
                record["counterparty"],
                record["reference"],
            )
            buckets[key].append(record)
        predictions = []
        number = 1
        for key in sorted(buckets):
            matched = _unique_trio(buckets[key])
            if matched is None:
                for record in buckets[key]:
                    predictions.append(escalation(record["record_id"], f"prd-exact-{number:06d}", "deterministic"))
                    number += 1
                continue
            predictions.append(_settlement(matched, f"prd-exact-{number:06d}"))
            number += 1
        return {
            "adapter": {"name": self.name, "role": "reference", "version": self.version},
            "predictions": predictions,
            "processing": run_processing("deterministic"),
            "schema_version": 1,
        }


def _unique_trio(bucket: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    banks = [record for record in bucket if record["source_type"] == SOURCE_BANK]
    ledgers = [record for record in bucket if record["source_type"] == SOURCE_LEDGER]
    invoices = [record for record in bucket if record["source_type"] == SOURCE_INVOICE]
    if len(banks) != 1 or len(ledgers) != 1 or len(invoices) != 1:
        return None
    bank, ledger, invoice = banks[0], ledgers[0], invoices[0]
    payable = invoice["direction"] == CREDIT
    if payable and (bank["direction"] != DEBIT or ledger["direction"] != CREDIT):
        return None
    if not payable and (bank["direction"] != CREDIT or ledger["direction"] != DEBIT):
        return None
    return [bank, ledger, invoice]


def _settlement(records: list[dict[str, Any]], prediction_id: str) -> dict[str, Any]:
    invoice = next(record for record in records if record["source_type"] == SOURCE_INVOICE)
    record_ids = [record["record_id"] for record in records]
    allocations = [
        {"amount_cents": record["amount_cents"], "invoice_id": invoice["record_id"], "record_id": record["record_id"]}
        for record in records
    ]
    return {
        "auto_resolved": True,
        "candidate_record_ids": [],
        "confidence": None,
        "counted_once_cents": 0,
        "discrepancy_cents": 0,
        "disposition": "matched",
        "duplicate_record_ids": [],
        "evidence": [
            {"field": "amount_cents", "record_id": record["record_id"], "value": record["amount_cents"]}
            for record in records
        ],
        "exception_type": None,
        "explanation": None,
        "groups": [{"allocations": allocations, "record_ids": record_ids}],
        "lifecycle": "resolved",
        "outstanding_cents": 0,
        "prediction_id": prediction_id,
        "processing": item_processing("deterministic"),
        "record_ids": record_ids,
        "review_required": False,
        "unmatched_record_ids": [],
    }
