"""Authoritative financial reporting amounts. Integer cents only.

These figures describe stored decisions. They do not authorize a settlement.
Bank, ledger, and invoice amounts that describe one settlement are counted once.
"""

from typing import Any


def reporting_amounts(decision: Any, records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return reporting fields for one decision and its source rows."""
    record_ids = [str(item) for item in (getattr(decision, "record_ids", None) or [])]
    rows = [records[record_id] for record_id in record_ids if record_id in records]
    authorized = bool(getattr(decision, "auto_resolved", False) or getattr(decision, "human_authorized", False))
    rule_id = str(getattr(decision, "rule_id", "") or "")
    exception_type = getattr(decision, "exception_type", None)
    stored_outstanding = max(0, int(getattr(decision, "outstanding_cents", 0) or 0))
    stored_discrepancy = max(0, int(getattr(decision, "discrepancy_cents", 0) or 0))
    currency = _one_currency(rows)
    authorized_allocation = _authorized_allocation_cents(decision, rows) if authorized else 0
    observed = _observed_shortfall(rows, currency, str(getattr(decision, "rule_id", "") or ""), authorized)
    missing = _missing_evidence(rule_id, exception_type, rows, currency)
    exposure, exposure_known = _unresolved_exposure(
        decision,
        rows,
        currency,
        authorized=authorized,
        missing=missing,
        observed=observed,
    )
    outstanding_known = authorized
    return {
        "currency": currency,
        "authorized_allocation_cents": authorized_allocation,
        "outstanding_cents": stored_outstanding,
        "outstanding_known": outstanding_known,
        "discrepancy_cents": stored_discrepancy,
        "discrepancy_known": True,
        "observed_shortfall_cents": observed,
        "missing_evidence_cents": missing,
        "unresolved_exposure_cents": exposure,
        "unresolved_exposure_known": exposure_known,
    }


def _one_currency(rows: list[dict[str, Any]]) -> str | None:
    currencies = {str(row.get("currency") or "") for row in rows}
    currencies.discard("")
    if len(currencies) != 1:
        return None
    return next(iter(currencies))


def _counted_cash(amounts: list[int | None]) -> int | None:
    values = [amount for amount in amounts if amount is not None]
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    if len(set(values)) == 1:
        return values[0]
    return sum(values)


def _amount(row: dict[str, Any]) -> int | None:
    value = row.get("amount_cents")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _authorized_allocation_cents(decision: Any, rows: list[dict[str, Any]]) -> int:
    groups = getattr(decision, "groups", None) or []
    invoice_ids = {str(row.get("record_id")) for row in rows if row.get("source_type") == "invoice"}
    total = 0
    seen: set[tuple[str, str]] = set()
    for group in groups:
        for item in group.get("allocations") or []:
            record_id = str(item.get("record_id") or "")
            invoice_id = str(item.get("invoice_id") or "")
            amount = item.get("amount_cents")
            if record_id not in invoice_ids or not isinstance(amount, int) or amount <= 0:
                continue
            key = (record_id, invoice_id)
            if key in seen:
                continue
            seen.add(key)
            total += amount
    if total:
        return total
    invoices = [_amount(row) for row in rows if row.get("source_type") == "invoice"]
    if invoices and all(amount is not None for amount in invoices):
        return sum(amount or 0 for amount in invoices)
    return 0


def _observed_shortfall(rows: list[dict[str, Any]], currency: str | None, rule_id: str, authorized: bool) -> int | None:
    if currency is None or not rows:
        return None
    invoices = [row for row in rows if row.get("source_type") == "invoice"]
    if len(invoices) > 1 and rule_id != "batched_payment" and not authorized:
        return None
    invoices = [row for row in rows if row.get("source_type") == "invoice"]
    banks = [row for row in rows if row.get("source_type") == "bank_statement"]
    ledgers = [row for row in rows if row.get("source_type") == "ledger"]
    if not invoices or not banks or not ledgers:
        return None
    invoice_amounts = [_amount(row) for row in invoices]
    bank_amounts = [_amount(row) for row in banks]
    ledger_amounts = [_amount(row) for row in ledgers]
    if None in invoice_amounts or None in bank_amounts or None in ledger_amounts:
        return None
    bank_total = _counted_cash(bank_amounts)
    ledger_total = _counted_cash(ledger_amounts)
    invoice_total = sum(amount or 0 for amount in invoice_amounts)
    if bank_total is None or ledger_total is None:
        return None
    if bank_total != ledger_total:
        return None
    if not all(_compatible_directions(banks[0], ledgers[0], invoice) for invoice in invoices):
        return None
    return abs(invoice_total - bank_total)


def _compatible_directions(bank: dict[str, Any], ledger: dict[str, Any], invoice: dict[str, Any]) -> bool:
    if invoice.get("direction") == "credit":
        return bank.get("direction") == "debit" and ledger.get("direction") == "credit"
    if invoice.get("direction") == "debit":
        return bank.get("direction") == "credit" and ledger.get("direction") == "debit"
    return False


def _missing_evidence(rule_id: str, exception_type: Any, rows: list[dict[str, Any]], currency: str | None) -> int | None:
    key = str(exception_type or rule_id)
    if key not in {"missing_bank", "missing_ledger", "missing_invoice"} or currency is None:
        return None
    amounts = {_amount(row) for row in rows}
    if None in amounts or len(amounts) != 1 or len(rows) != 2:
        return None
    return next(iter(amounts))


def _unresolved_exposure(
    decision: Any,
    rows: list[dict[str, Any]],
    currency: str | None,
    *,
    authorized: bool,
    missing: int | None,
    observed: int | None,
) -> tuple[int | None, bool]:
    if authorized:
        outstanding = max(0, int(getattr(decision, "outstanding_cents", 0) or 0))
        return outstanding, True
    if currency is None or not rows:
        return None, False
    rule_id = str(getattr(decision, "rule_id", "") or "")
    exception_type = str(getattr(decision, "exception_type", "") or "")
    key = exception_type or rule_id
    if missing is not None:
        return missing, True
    duplicates = [str(item) for item in (getattr(decision, "duplicate_record_ids", None) or [])]
    if duplicates:
        amounts = {_amount(row) for row in rows if str(row.get("record_id")) in set(duplicates)}
        if None in amounts or len(amounts) != 1:
            return None, False
        return next(iter(amounts)), True
    if key == "ambiguous":
        banks = [_amount(row) for row in rows if row.get("source_type") == "bank_statement"]
        if len(banks) != 1 or banks[0] is None:
            return None, False
        return banks[0], True
    if key == "conflicting_evidence":
        banks = [_amount(row) for row in rows if row.get("source_type") == "bank_statement"]
        if len(banks) != 1 or banks[0] is None:
            return None, False
        return banks[0], True
    if key in {"partial_or_amount_discrepancy", "amount_overpayment", "date_discrepancy"}:
        invoices = [_amount(row) for row in rows if row.get("source_type") == "invoice"]
        if len(invoices) != 1 or invoices[0] is None:
            return None, False
        if key == "partial_or_amount_discrepancy" and observed is None:
            return None, False
        return invoices[0], True
    if len(rows) == 1:
        return None, False
    return None, False
