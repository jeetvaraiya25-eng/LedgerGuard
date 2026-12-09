"""Shared allocation state. A rejected attempt does not change committed amounts."""

from collections import defaultdict

from app.matching.models import Allocation, Record


class Books:
    def __init__(self, records: list[Record]) -> None:
        self.records = {record.record_id: record for record in records}
        self.available = {record.record_id: record.amount_cents for record in records}
        self.used: set[str] = set()

    def consumed(self, record_id: str) -> bool:
        return record_id in self.used

    def snapshot(self) -> tuple[dict[str, int], set[str]]:
        return dict(self.available), set(self.used)

    def restore(self, shot: tuple[dict[str, int], set[str]]) -> None:
        self.available = dict(shot[0])
        self.used = set(shot[1])

    def can_commit(self, record_ids: list[str], allocations: list[Allocation]) -> bool:
        if any(record_id in self.used for record_id in record_ids):
            return False
        if any(record_id not in self.records for record_id in record_ids):
            return False
        if any(allocation.record_id not in record_ids for allocation in allocations):
            return False
        needed: dict[str, int] = defaultdict(int)
        for allocation in allocations:
            if allocation.amount_cents <= 0 or allocation.record_id not in self.records:
                return False
            needed[allocation.record_id] += allocation.amount_cents
        for record_id, amount in needed.items():
            if amount > self.available[record_id]:
                return False
        return _sources_balance(allocations, self.records) and _directions_ok(record_ids, self.records)

    def commit(self, record_ids: list[str], allocations: list[Allocation]) -> bool:
        if not self.can_commit(record_ids, allocations):
            return False
        for allocation in allocations:
            self.available[allocation.record_id] -= allocation.amount_cents
        self.used.update(record_ids)
        return True


def _sources_balance(allocations: list[Allocation], records: dict[str, Record]) -> bool:
    if not allocations:
        return True
    totals: dict[str, int] = defaultdict(int)
    for allocation in allocations:
        totals[records[allocation.record_id].source_type] += allocation.amount_cents
    return len(set(totals.values())) == 1


def _directions_ok(record_ids: list[str], records: dict[str, Record]) -> bool:
    chosen = [records[record_id] for record_id in record_ids]
    invoices = [record for record in chosen if record.source_type == "invoice"]
    if not invoices:
        return True
    if len({record.direction for record in invoices}) != 1:
        return False
    bank_direction, ledger_direction = cash_directions(invoices[0].direction)
    for record in chosen:
        if record.source_type == "bank_statement" and record.direction != bank_direction:
            return False
        if record.source_type == "ledger" and record.direction != ledger_direction:
            return False
    return True


def cash_directions(invoice_direction: str) -> tuple[str, str]:
    """cash-v1. Credit invoice: bank debit, ledger credit. Debit invoice: the reverse."""
    if invoice_direction == "credit":
        return "debit", "credit"
    return "credit", "debit"
