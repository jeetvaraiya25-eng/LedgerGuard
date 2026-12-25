"""CSV and JSON ingestion. Amounts become integer cents without binary floats."""

import csv
import hashlib
import io
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from app.currency import SUPPORTED_SET, normalize_currency
from app.matching.config import MatchConfig
from app.matching.models import MatchInputError
from app.matching.validate import load_records, raw_row_hash

MAX_BYTES = 1_000_000
MAX_ROWS = 5_000
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(csv|json)")
_AMOUNT = re.compile(r"[0-9]+\.[0-9]{2}")
_RECORD_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}")
_SOURCES = frozenset({"bank_statement", "ledger", "invoice"})
_OPTIONAL = frozenset({"account_id", "raw_row_hash", "amount", "amount_cents", "source_type"})
_REQUIRED = ("record_id", "currency", "booked_on", "counterparty", "reference", "description", "direction")
_COLUMNS = set(_REQUIRED) | _OPTIONAL


class IngestError(ValueError):
    """Structured row errors. Nothing from the file is stored when this is raised."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        self.errors = errors
        super().__init__("ingestion_rejected")


def safe_filename(filename: str) -> str:
    """Accept a plain file name. Reject paths and unexpected suffixes."""
    if not isinstance(filename, str) or "/" in filename or "\\" in filename or filename != filename.strip():
        raise IngestError([_issue(0, "filename", "File name must be a plain CSV or JSON name.")])
    if not _NAME.fullmatch(filename):
        raise IngestError([_issue(0, "filename", "File name must be a plain CSV or JSON name.")])
    return filename


def parse_upload(
    filename: str,
    content: bytes,
    source_type: str,
    expected_currency: str | None = None,
) -> list[dict[str, Any]]:
    """Validate one file and return canonical records. Invalid files raise."""
    safe_filename(filename)
    if source_type not in _SOURCES:
        raise IngestError([_issue(0, "source_type", "Source type must be bank_statement, ledger, or invoice.")])
    if not isinstance(content, bytes) or not content or len(content) > MAX_BYTES:
        raise IngestError([_issue(0, "file", "File must be a non-empty CSV or JSON document of at most 1 MB.")])
    if b"\x00" in content:
        raise IngestError([_issue(0, "file", "Binary files are not supported.")])
    if filename.endswith(".json"):
        rows = _json_rows(content, source_type)
    else:
        rows = _csv_rows(content, source_type, expected_currency)
    if not rows or len(rows) > MAX_ROWS:
        raise IngestError([_issue(0, "file", "File must contain between 1 and 5000 records.")])
    canonical, errors = _canonicalize(rows, source_type, expected_currency)
    currencies = {row["currency"] for row in canonical}
    if len(currencies) > 1:
        errors.append(_issue(0, "currency", "A file must use one supported currency."))
    if errors:
        raise IngestError(errors)
    try:
        grouped = {"bank_statement": [], "ledger": [], "invoice": []}
        grouped[source_type] = canonical
        load_records(
            grouped["bank_statement"],
            grouped["ledger"],
            grouped["invoice"],
            MatchConfig(currencies=(expected_currency,) if expected_currency else MatchConfig().currencies),
        )
    except MatchInputError as exc:
        raise IngestError(
            [_issue(0, item.get("field", "record"), item.get("message", "Record was rejected.")) for item in exc.errors]
        ) from None
    return canonical


def content_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _json_rows(content: bytes, source_type: str) -> list[Any]:
    try:
        payload = json.loads(content.decode("utf-8"))
    except (ValueError, RecursionError):
        raise IngestError([_issue(0, "file", "JSON file must be UTF-8.")]) from None
    if isinstance(payload, dict):
        if payload.get("source_type") not in (None, source_type):
            raise IngestError([_issue(0, "source_type", "Source type does not match the upload.")])
        payload = payload.get("records")
    if not isinstance(payload, list):
        raise IngestError([_issue(0, "file", "JSON file must contain a records array.")])
    return payload


def _csv_rows(content: bytes, source_type: str, expected_currency: str | None) -> list[dict[str, str]]:
    try:
        text = content.decode("utf-8")
    except UnicodeError:
        raise IngestError([_issue(0, "file", "CSV file must be UTF-8.")]) from None
    if text.startswith("\ufeff"):
        text = text[1:]
    try:
        reader = csv.DictReader(io.StringIO(text), strict=True)
        fieldnames = reader.fieldnames or []
        unknown = [name for name in fieldnames if name not in _COLUMNS]
        required = [name for name in _REQUIRED if name != "currency" or expected_currency is None]
        missing = [name for name in required if name not in fieldnames]
        if unknown or missing or ("amount" not in fieldnames and "amount_cents" not in fieldnames):
            raise IngestError([_issue(1, "columns", "CSV columns do not match the documented format.")])
        rows = []
        for row in reader:
            if len(rows) >= MAX_ROWS or None in row or len(set(fieldnames)) != len(fieldnames):
                raise IngestError([_issue(0, "file", "Too many records or invalid CSV columns.")])
            rows.append(row)
        return rows
    except csv.Error:
        raise IngestError([_issue(0, "file", "CSV file could not be read.")]) from None


def _canonicalize(
    rows: list[Any],
    source_type: str,
    expected_currency: str | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    canonical: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if len(errors) >= 100:
            break
        if not isinstance(row, dict) or any(isinstance(v, (dict, list)) for v in row.values()):
            errors.append(_issue(index, "record", "Record must be an object."))
            continue
        if any(isinstance(v, str) and ("\x00" in v or re.search(r"[\ud800-\udfff]", v)) for v in row.values()):
            errors.append(_issue(index, "record", "Invalid text encoding."))
            continue
        built = _one(index, row, source_type, seen, errors, expected_currency)
        if built is not None:
            canonical.append(built)
    return canonical, errors


def _one(
    index: int,
    row: dict[str, Any],
    source_type: str,
    seen: set[str],
    errors: list[dict[str, Any]],
    expected_currency: str | None,
) -> dict[str, Any] | None:
    if row.get("source_type") not in {None, "", source_type}:
        errors.append(_issue(index, "source_type", "Source type does not match the upload."))
    record_id = row.get("record_id")
    if not isinstance(record_id, str) or not _RECORD_ID.fullmatch(record_id.strip()):
        errors.append(_issue(index, "record_id", "Record id must be a short identifier."))
        record_id = ""
    else:
        record_id = record_id.strip()
        if record_id in seen:
            errors.append(_issue(index, "record_id", "Record id is duplicated."))
        seen.add(record_id)
    amount = _cents(index, row, errors)
    raw_currency = row.get("currency")
    if raw_currency in {None, ""}:
        if expected_currency:
            currency = expected_currency
        else:
            errors.append(_issue(index, "currency", "Currency is required."))
            currency = ""
    else:
        currency = normalize_currency(raw_currency) or ""
        if not currency or currency not in SUPPORTED_SET:
            errors.append(_issue(index, "currency", "Currency is not supported."))
            currency = ""
        elif expected_currency and currency != expected_currency:
            errors.append(
                _issue(
                    index,
                    "currency",
                    f"Currency {currency} does not match the workspace currency {expected_currency}.",
                )
            )
    direction = row.get("direction")
    if not isinstance(direction, str) or direction.strip() not in {"debit", "credit"}:
        errors.append(_issue(index, "direction", "Direction must be debit or credit."))
        direction = ""
    else:
        direction = direction.strip()
    booked = row.get("booked_on")
    if not isinstance(booked, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", booked.strip()):
        errors.append(_issue(index, "booked_on", "Date must be YYYY-MM-DD."))
        booked = ""
    else:
        booked = booked.strip()
    text_fields = {}
    limits = {"counterparty": 200, "reference": 120, "description": 2000}
    for field, limit in limits.items():
        value = row.get(field)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit or _unsafe(value):
            errors.append(_issue(index, field, f"{field} is required."))
            text_fields[field] = ""
        else:
            text_fields[field] = value.strip()
    account = row.get("account_id")
    if source_type == "bank_statement":
        if not isinstance(account, str) or not account.strip() or len(account.strip()) > 80 or _unsafe(account):
            errors.append(_issue(index, "account_id", "Bank account id is required."))
            account_id = None
        else:
            account_id = account.strip()
    elif account not in {None, ""}:
        errors.append(_issue(index, "account_id", "Only bank records carry an account id."))
        account_id = None
    else:
        account_id = None
    if any(item["row"] == index for item in errors):
        return None
    canonical = {
        "account_id": account_id,
        "amount_cents": amount,
        "booked_on": booked,
        "counterparty": text_fields["counterparty"],
        "currency": currency,
        "description": text_fields["description"],
        "direction": direction,
        "record_id": record_id,
        "reference": text_fields["reference"],
        "source_type": source_type,
    }
    digest = raw_row_hash(canonical)
    claimed = row.get("raw_row_hash")
    if isinstance(claimed, str) and claimed.strip() and claimed.strip() != digest:
        errors.append(_issue(index, "raw_row_hash", "Raw-row hash does not match the financial fields."))
        return None
    canonical["raw_row_hash"] = digest
    return canonical


def _cents(index: int, row: dict[str, Any], errors: list[dict[str, Any]]) -> int:
    cents_present = "amount_cents" in row and row.get("amount_cents") not in {None, ""}
    amount_present = "amount" in row and row.get("amount") not in {None, ""}
    if cents_present == amount_present:
        errors.append(_issue(index, "amount", "Provide amount_cents or a two-decimal amount, not both."))
        return 0
    if cents_present:
        value = row.get("amount_cents")
        if isinstance(value, str) and len(value.strip()) <= 16 and value.strip().isascii() and value.strip().isdecimal():
            value = int(value.strip())
        if type(value) is not int or isinstance(value, bool) or value <= 0 or value > 10**15:
            errors.append(_issue(index, "amount_cents", "Amount must be a positive whole number in minor units, for example 1234 for 12.34."))
            return 0
        return value
    raw = row.get("amount")
    if not isinstance(raw, str) or len(raw.strip()) > 20 or not _AMOUNT.fullmatch(raw.strip()):
        errors.append(_issue(index, "amount", "Amount must be a decimal with exactly two digits, such as 12.34."))
        return 0
    try:
        parsed = Decimal(raw.strip())
        cents = int((parsed * 100).to_integral_value())
    except (InvalidOperation, ValueError):
        errors.append(_issue(index, "amount", "Amount must be a decimal with exactly two digits, such as 12.34."))
        return 0
    if cents <= 0:
        errors.append(_issue(index, "amount", "Amount must be greater than zero."))
        return 0
    if cents > 10**15:
        errors.append(_issue(index, "amount", "Amount is above the supported maximum of 10,000,000,000,000.00."))
        return 0
    return cents


def _unsafe(value: str) -> bool:
    return any(ord(character) < 32 for character in value)


def _issue(row: int, field: str, message: str) -> dict[str, Any]:
    return {"row": row, "field": field, "message": message}
