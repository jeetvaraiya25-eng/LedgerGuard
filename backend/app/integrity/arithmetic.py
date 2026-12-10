"""Integer-cent checks recomputed from source rows. The three sources are not added together."""

from collections import defaultdict
from datetime import date

from app.matching.models import Allocation, Record


class Ledger:
    """In-memory commitments. A failed attempt restores the previous state."""

    def __init__(self, records: dict[str, Record]) -> None:
        self.records = records
        self.available = {record_id: record.amount_cents for record_id, record in records.items()}
        self.used: set[str] = set()

    def snapshot(self) -> tuple[dict[str, int], set[str]]:
        return dict(self.available), set(self.used)

    def restore(self, shot: tuple[dict[str, int], set[str]]) -> None:
        self.available = dict(shot[0])
        self.used = set(shot[1])

    def can_commit(self, record_ids: list[str], allocations: list[Allocation]) -> bool:
        if any(record_id in self.used or record_id not in self.records for record_id in record_ids):
            return False
        needed: dict[str, int] = defaultdict(int)
        for allocation in allocations:
            if allocation.amount_cents <= 0 or allocation.record_id not in self.records:
                return False
            if allocation.invoice_id not in self.records:
                return False
            needed[allocation.record_id] += allocation.amount_cents
        for record_id, amount in needed.items():
            if amount > self.available[record_id]:
                return False
        return balanced(allocations, self.records) and directions_ok([self.records[record_id] for record_id in record_ids])

    def commit(self, record_ids: list[str], allocations: list[Allocation]) -> bool:
        shot = self.snapshot()
        if not self.can_commit(record_ids, allocations):
            return False
        for allocation in allocations:
            self.available[allocation.record_id] -= allocation.amount_cents
        self.used.update(record_ids)
        if any(self.available[record_id] < 0 for record_id in record_ids):
            self.restore(shot)
            return False
        return True


def balanced(allocations: list[Allocation], records: dict[str, Record]) -> bool:
    if not allocations:
        return False
    totals: dict[str, int] = defaultdict(int)
    for allocation in allocations:
        record = records.get(allocation.record_id)
        if record is None:
            return False
        totals[record.source_type] += allocation.amount_cents
    values = [totals.get(source, 0) for source in ("bank_statement", "ledger", "invoice")]
    return values[0] > 0 and len(set(values)) == 1


def directions_ok(records: list[Record]) -> bool:
    invoices = [record for record in records if record.source_type == "invoice"]
    if not invoices or len({record.direction for record in invoices}) != 1:
        return False
    bank_direction, ledger_direction = ("debit", "credit") if invoices[0].direction == "credit" else ("credit", "debit")
    for record in records:
        if record.source_type == "bank_statement" and record.direction != bank_direction:
            return False
        if record.source_type == "ledger" and record.direction != ledger_direction:
            return False
        if record.direction not in {"debit", "credit"}:
            return False
    return True


def day_gap(left: date, right: date) -> int:
    return abs((left - right).days)


def allocations_of(groups: list[dict]) -> list[Allocation]:
    found: list[Allocation] = []
    for group in groups:
        for item in group.get("allocations") or []:
            amount = item.get("amount_cents")
            record_id = item.get("record_id")
            invoice_id = item.get("invoice_id")
            if type(amount) is not int or not isinstance(record_id, str) or not isinstance(invoice_id, str):
                continue
            found.append(Allocation(record_id, invoice_id, amount))
    return found
