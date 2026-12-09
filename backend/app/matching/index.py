"""Bounded indexes. Lookups are sorted by record id so ties do not depend on input order."""

from collections import defaultdict
from datetime import date

from app.matching.models import Record


class Index:
    def __init__(self, records: list[Record]) -> None:
        self.by_id = {record.record_id: record for record in records}
        self.by_ref: dict[tuple[str, str, str], list[Record]] = defaultdict(list)
        self.by_amount: dict[tuple[str, str, int], list[Record]] = defaultdict(list)
        self.by_party: dict[tuple[str, str, str], list[Record]] = defaultdict(list)
        ordered = sorted(records, key=lambda record: record.record_id)
        for record in ordered:
            self.by_ref[(record.currency, record.source_type, record.normalized_reference)].append(record)
            self.by_amount[(record.currency, record.source_type, record.amount_cents)].append(record)
            self.by_party[(record.currency, record.source_type, record.normalized_counterparty)].append(record)

    def by_reference(self, currency: str, source: str, normalized_reference: str) -> list[Record]:
        return list(self.by_ref.get((currency, source, normalized_reference), ()))

    def by_party_name(self, currency: str, source: str, normalized_counterparty: str) -> list[Record]:
        return list(self.by_party.get((currency, source, normalized_counterparty), ()))


def within_days(left: date, right: date) -> int:
    return abs((left - right).days)


def same_currency(records: list[Record]) -> bool:
    return len({record.currency for record in records}) == 1
