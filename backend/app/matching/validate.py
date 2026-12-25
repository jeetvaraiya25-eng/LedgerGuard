"""Reject malformed financial inputs before any matching starts."""

import hashlib
import json
from datetime import date
from typing import Any

from app.matching.config import MatchConfig
from app.matching.models import MatchInputError, Record
from app.matching.normalize import normalize_counterparty, normalize_reference

HASH_FIELDS = (
    "source_type",
    "amount_cents",
    "currency",
    "booked_on",
    "counterparty",
    "reference",
    "description",
    "direction",
    "account_id",
)
DIRECTIONS = frozenset({"debit", "credit"})
SOURCES = frozenset({"bank_statement", "ledger", "invoice"})


def raw_row_hash(record: dict[str, Any]) -> str:
    """Same canonical hash as the dataset files: compact JSON, sorted keys, no record id."""
    try:
        body = {field: record[field] for field in HASH_FIELDS}
    except KeyError:
        return ""
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def load_records(
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    config: MatchConfig,
) -> list[Record]:
    errors: list[dict[str, str]] = []
    loaded: list[Record] = []
    seen: set[str] = set()
    for source, rows in (
        ("bank_statement", bank),
        ("ledger", ledger),
        ("invoice", invoices),
    ):
        if not isinstance(rows, list):
            errors.append(_error(source, "", "source_type", "Source collection must be a list."))
            continue
        for index, row in enumerate(rows):
            loaded_row = _one(source, index, row, config, seen, errors)
            if loaded_row is not None:
                loaded.append(loaded_row)
    if errors:
        raise MatchInputError(errors)
    loaded.sort(key=lambda record: record.record_id)
    return loaded


def _one(
    source: str,
    index: int,
    row: Any,
    config: MatchConfig,
    seen: set[str],
    errors: list[dict[str, str]],
) -> Record | None:
    prefix = f"{source}[{index}]"
    if not isinstance(row, dict):
        errors.append(_error(source, prefix, "record", "Record must be an object."))
        return None
    record_id = row.get("record_id")
    if not isinstance(record_id, str) or not record_id:
        errors.append(_error(source, prefix, "record_id", "Record id is required."))
        record_id = prefix
    elif record_id in seen:
        errors.append(_error(source, record_id, "record_id", "Record id is duplicated."))
    else:
        seen.add(record_id)
    if row.get("source_type") != source:
        errors.append(_error(source, str(record_id), "source_type", "Source type does not match the collection."))
    amount = row.get("amount_cents")
    if type(amount) is not int or amount <= 0:
        errors.append(_error(source, str(record_id), "amount_cents", "Amount must be a positive whole number in minor units, for example 1234 for 12.34."))
        amount = 0
    currency = row.get("currency")
    if currency not in config.currencies:
        errors.append(_error(source, str(record_id), "currency", "Currency is not supported."))
        currency = ""
    direction = row.get("direction")
    if direction not in DIRECTIONS:
        errors.append(_error(source, str(record_id), "direction", "Direction must be debit or credit."))
        direction = ""
    try:
        booked = date.fromisoformat(row.get("booked_on"))
    except (TypeError, ValueError):
        errors.append(_error(source, str(record_id), "booked_on", "Date must be an ISO date."))
        booked = date(1970, 1, 1)
    for field in ("counterparty", "reference", "description"):
        if not isinstance(row.get(field), str) or not row.get(field).strip():
            errors.append(_error(source, str(record_id), field, f"{field} is required."))
    account_id = row.get("account_id")
    if source == "bank_statement":
        if not isinstance(account_id, str) or not account_id.strip():
            errors.append(_error(source, str(record_id), "account_id", "Bank account id is required."))
    elif account_id is not None:
        errors.append(_error(source, str(record_id), "account_id", "Only bank records carry an account id."))
    digest = row.get("raw_row_hash")
    if not isinstance(digest, str) or not digest:
        errors.append(_error(source, str(record_id), "raw_row_hash", "Raw-row hash is required."))
    elif digest != raw_row_hash(row):
        errors.append(_error(source, str(record_id), "raw_row_hash", "Raw-row hash does not match the financial fields."))
    if any(item["record_id"] == str(record_id) for item in errors):
        return None
    return Record(
        record_id=str(record_id),
        source_type=source,
        amount_cents=amount,
        currency=str(currency),
        booked_on=booked,
        counterparty=row["counterparty"],
        reference=row["reference"],
        description=row["description"],
        direction=direction,
        account_id=account_id if source == "bank_statement" else None,
        raw_row_hash=digest,
        normalized_counterparty=normalize_counterparty(row["counterparty"]),
        normalized_reference=normalize_reference(row["reference"]),
    )


def _error(source: str, record_id: str, field: str, message: str) -> dict[str, str]:
    return {"source_type": source, "record_id": record_id, "field": field, "message": message}
