"""Machine-checkable evidence taken from the source rows. No invented facts."""

from typing import Any

from app.matching.models import Allocation, Record

SOURCE_FIELDS = (
    "amount_cents",
    "currency",
    "booked_on",
    "counterparty",
    "reference",
    "direction",
    "source_type",
)


def field_evidence(record: Record) -> list[dict[str, Any]]:
    source = record.as_source()
    return [{"field": field, "record_id": record.record_id, "value": source[field]} for field in SOURCE_FIELDS]


def allocation_evidence(allocations: list[Allocation]) -> list[dict[str, Any]]:
    return [
        {
            "amount_cents": allocation.amount_cents,
            "invoice_id": allocation.invoice_id,
            "kind": "allocation",
            "record_id": allocation.record_id,
        }
        for allocation in allocations
    ]


def pack_evidence(records: list[Record], allocations: list[Allocation]) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for record in sorted(records, key=lambda item: item.record_id):
        evidence.extend(field_evidence(record))
    evidence.extend(allocation_evidence(allocations))
    return evidence
