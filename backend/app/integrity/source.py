"""Source snapshot checks. A hash only shows the row still matches the input that was supplied."""

from collections import defaultdict
from typing import Any

from app.matching.config import MatchConfig
from app.matching.models import MatchInputError, Record
from app.matching.validate import load_records, raw_row_hash


class SourceSnapshot:
    def __init__(self, records: dict[str, Record], invalid_ids: set[str], duplicate_ids: set[str], errors: list[str]) -> None:
        self.records = records
        self.invalid_ids = invalid_ids
        self.duplicate_ids = duplicate_ids
        self.errors = errors


def snapshot(bank: list[dict[str, Any]], ledger: list[dict[str, Any]], invoices: list[dict[str, Any]], config: MatchConfig) -> SourceSnapshot:
    invalid: set[str] = set()
    errors: list[str] = []
    for rows in (bank, ledger, invoices):
        if not isinstance(rows, list):
            errors.append("source_collection")
            continue
        for row in rows:
            if not isinstance(row, dict):
                errors.append("source_row")
                continue
            record_id = row.get("record_id")
            claimed = row.get("raw_row_hash")
            if isinstance(claimed, str) and claimed and claimed != raw_row_hash(row):
                if isinstance(record_id, str):
                    invalid.add(record_id)
                errors.append("hash_mismatch")
    try:
        loaded = load_records(bank, ledger, invoices, config)
    except MatchInputError:
        return SourceSnapshot({}, invalid, set(), errors + ["malformed_source"])
    by_id = {record.record_id: record for record in loaded}
    hashes: dict[str, list[str]] = defaultdict(list)
    for record in loaded:
        hashes[record.raw_row_hash].append(record.record_id)
    duplicates = {record_id for grouped in hashes.values() if len(grouped) > 1 for record_id in grouped}
    if len(by_id) != len(loaded):
        errors.append("duplicate_record_id")
    return SourceSnapshot(by_id, invalid, duplicates, errors)
