"""Read-only tools scoped to one investigation. They cannot see labels or other cases."""

from typing import Any

from rapidfuzz.fuzz import token_set_ratio

from app.matching.books import Books
from app.matching.models import Allocation, Record
from app.matching.normalize import normalize_reference

ALLOWLIST = frozenset(
    {
        "get_record",
        "list_candidates",
        "search_reference",
        "compare_counterparties",
        "sum_cents",
        "compare_dates",
        "remaining_amounts",
        "validate_allocation",
        "deterministic_evidence",
    }
)
MAX_RESULTS = 8
TEXT_LIMIT = 240


class ToolError(ValueError):
    def __init__(self, category: str) -> None:
        self.category = category
        super().__init__(category)


class CaseTools:
    def __init__(self, records: list[Record], evidence: list[dict[str, Any]], consumed: set[str]) -> None:
        self.records = {record.record_id: record for record in records}
        self.evidence = evidence
        self.consumed = set(consumed)
        self.calls: list[str] = []

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in ALLOWLIST:
            raise ToolError("unknown_tool")
        self.calls.append(name)
        handler = getattr(self, name)
        try:
            return handler(arguments)
        except ToolError:
            raise
        except (TypeError, ValueError):
            raise ToolError("invalid_arguments") from None

    def get_record(self, arguments: dict[str, Any]) -> dict[str, Any]:
        record = self._record(arguments.get("record_id"))
        body = record.as_source()
        body["description"] = _clip(body["description"])
        body["counterparty"] = _clip(body["counterparty"])
        body["reference"] = _clip(body["reference"])
        return body

    def list_candidates(self, arguments: dict[str, Any]) -> dict[str, Any]:
        del arguments
        rows = [self.get_record({"record_id": record_id}) for record_id in sorted(self.records)]
        return {"records": rows[:MAX_RESULTS]}

    def search_reference(self, arguments: dict[str, Any]) -> dict[str, Any]:
        needle = normalize_reference(str(arguments.get("reference") or ""))
        if not needle:
            raise ToolError("invalid_arguments")
        found = [
            record.record_id
            for record in sorted(self.records.values(), key=lambda item: item.record_id)
            if needle in record.normalized_reference
        ]
        chosen = found[:MAX_RESULTS]
        return {"record_ids": chosen, "facts": [self.get_record({"record_id": record_id}) for record_id in chosen]}

    def compare_counterparties(self, arguments: dict[str, Any]) -> dict[str, Any]:
        left = self._record(arguments.get("record_id"))
        right = self._record(arguments.get("other_record_id"))
        return {
            "normalized_equal": left.normalized_counterparty == right.normalized_counterparty,
            "token_set_ratio": float(token_set_ratio(left.normalized_counterparty, right.normalized_counterparty)),
        }

    def sum_cents(self, arguments: dict[str, Any]) -> dict[str, Any]:
        amounts = arguments.get("amounts_cents")
        if not isinstance(amounts, list) or any(type(amount) is not int for amount in amounts):
            raise ToolError("invalid_arguments")
        return {"total_cents": sum(amounts)}

    def compare_dates(self, arguments: dict[str, Any]) -> dict[str, Any]:
        from datetime import date

        try:
            left = date.fromisoformat(str(arguments.get("left_date")))
            right = date.fromisoformat(str(arguments.get("right_date")))
        except ValueError as exc:
            raise ToolError("invalid_arguments") from exc
        return {"day_gap": abs((left - right).days)}

    def remaining_amounts(self, arguments: dict[str, Any]) -> dict[str, Any]:
        del arguments
        return {
            record_id: 0 if record_id in self.consumed else record.amount_cents
            for record_id, record in sorted(self.records.items())
        }

    def validate_allocation(self, arguments: dict[str, Any]) -> dict[str, Any]:
        allocations = _allocations(arguments)
        books = Books(list(self.records.values()))
        for record_id in self.consumed:
            if record_id in books.records:
                books.used.add(record_id)
        record_ids = sorted({item.record_id for item in allocations} | {item.invoice_id for item in allocations})
        ok = books.can_commit(record_ids, allocations)
        return {"ok": ok}

    def deterministic_evidence(self, arguments: dict[str, Any]) -> dict[str, Any]:
        del arguments
        return {"evidence": self.evidence[:40]}

    def _record(self, record_id: Any) -> Record:
        if not isinstance(record_id, str) or record_id not in self.records:
            raise ToolError("invalid_arguments")
        return self.records[record_id]


def _allocations(arguments: dict[str, Any]) -> list[Allocation]:
    records = arguments.get("allocation_record_ids")
    invoices = arguments.get("allocation_invoice_ids")
    amounts = arguments.get("allocation_amounts")
    if not isinstance(records, list) or not isinstance(invoices, list) or not isinstance(amounts, list):
        raise ToolError("invalid_arguments")
    if not records or len(records) != len(invoices) or len(records) != len(amounts):
        raise ToolError("invalid_arguments")
    built = []
    for record_id, invoice_id, amount in zip(records, invoices, amounts, strict=True):
        if not isinstance(record_id, str) or not isinstance(invoice_id, str) or type(amount) is not int:
            raise ToolError("invalid_arguments")
        built.append(Allocation(record_id, invoice_id, amount))
    return built


def _clip(value: str) -> str:
    return value[:TEXT_LIMIT]


_PUBLIC_KEYS = frozenset(
    {
        "amount_cents",
        "booked_on",
        "counterparty",
        "currency",
        "day_gap",
        "description",
        "direction",
        "evidence",
        "facts",
        "field",
        "invoice_id",
        "kind",
        "normalized_equal",
        "ok",
        "record_id",
        "record_ids",
        "records",
        "reference",
        "source_type",
        "token_set_ratio",
        "total_cents",
        "value",
    }
)


def public_facts(result: dict[str, Any]) -> dict[str, Any]:
    """Facts a tool may show the model. Hashes, account ids, and unknown keys are dropped."""
    cleaned = _public_value(result)
    return cleaned if isinstance(cleaned, dict) else {}


def _public_value(value: Any) -> Any:
    if isinstance(value, dict):
        kept: dict[str, Any] = {}
        for key, item in value.items():
            if key not in _PUBLIC_KEYS:
                continue
            if key in {"records", "facts", "evidence"} and isinstance(item, list):
                kept[key] = [_public_value(entry) for entry in item[:MAX_RESULTS]]
                continue
            kept[key] = _public_value(item)
        return kept
    if isinstance(value, list):
        return [_public_value(item) for item in value[:MAX_RESULTS]]
    if isinstance(value, str):
        return value[:TEXT_LIMIT]
    if type(value) in {int, float, bool}:
        return value
    return None
