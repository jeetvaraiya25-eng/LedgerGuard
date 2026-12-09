"""Financial integrity of a prediction set. These checks do not award a match."""

from collections import defaultdict
from typing import Any

from eval.generator.spec import CREDIT, DEBIT, SOURCE_BANK, SOURCE_INVOICE, SOURCE_LEDGER


def evaluate_integrity(
    predictions: list[dict[str, Any]],
    record_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    violations: list[dict[str, Any]] = []
    allocated: dict[str, int] = defaultdict(int)
    for prediction in predictions:
        for group in prediction.get("groups") or []:
            members = [record_by_id[record_id] for record_id in group.get("record_ids") or [] if record_id in record_by_id]
            allocations = group.get("allocations") or []
            for allocation in allocations:
                record_id = allocation["record_id"]
                amount = allocation["amount_cents"]
                if type(amount) is not int:
                    violations.append(_violation(prediction, "non_integer_amount", record_id))
                    continue
                allocated[record_id] += amount
            if allocations:
                _check_group(prediction, members, allocations, record_by_id, violations)
        _check_outstanding(prediction, record_by_id, violations)
        _check_discrepancy(prediction, record_by_id, violations)
        _check_ambiguous_shape(prediction, record_by_id, violations)
    for record_id, used in allocated.items():
        record = record_by_id.get(record_id)
        if record is not None and used > record["amount_cents"]:
            violations.append(
                {
                    "code": "over_allocation",
                    "prediction_id": None,
                    "record_id": record_id,
                    "detail": "Allocated cents exceed the source record.",
                }
            )
    _check_duplicate_counting(predictions, record_by_id, allocated, violations)
    return violations


def _check_group(
    prediction: dict[str, Any],
    members: list[dict[str, Any]],
    allocations: list[dict[str, Any]],
    record_by_id: dict[str, dict[str, Any]],
    violations: list[dict[str, Any]],
) -> None:
    currencies = {record["currency"] for record in members}
    if len(currencies) > 1:
        violations.append(_violation(prediction, "currency_mismatch", None))
    _check_directions(prediction, members, violations)
    by_source: dict[str, int] = defaultdict(int)
    bank_ids: set[str] = set()
    invoices: set[str] = set()
    for allocation in allocations:
        source = record_by_id[allocation["record_id"]]["source_type"]
        by_source[source] += allocation["amount_cents"]
        if source == SOURCE_BANK:
            bank_ids.add(allocation["record_id"])
        if source == SOURCE_INVOICE:
            invoices.add(allocation["invoice_id"])
    # The three sources describe one settlement. Their allocated cents must agree.
    # They are not added together.
    if len(set(by_source.values())) != 1:
        if len(bank_ids) > 1:
            code = "split_total_mismatch"
        elif len(invoices) > 1:
            code = "batch_total_mismatch"
        else:
            code = "unbalanced_sources"
        violations.append(_violation(prediction, code, None))


def _check_directions(prediction: dict[str, Any], members: list[dict[str, Any]], violations: list[dict[str, Any]]) -> None:
    invoices = [record for record in members if record["source_type"] == SOURCE_INVOICE]
    if not invoices:
        return
    if len({record["direction"] for record in invoices}) != 1:
        violations.append(_violation(prediction, "direction_incompatible", invoices[0]["record_id"]))
        return
    payable = invoices[0]["direction"] == CREDIT
    for record in members:
        if record["source_type"] == SOURCE_BANK and record["direction"] != (DEBIT if payable else CREDIT):
            violations.append(_violation(prediction, "direction_incompatible", record["record_id"]))
        if record["source_type"] == SOURCE_LEDGER and record["direction"] != (CREDIT if payable else DEBIT):
            violations.append(_violation(prediction, "direction_incompatible", record["record_id"]))


def _check_outstanding(
    prediction: dict[str, Any],
    record_by_id: dict[str, dict[str, Any]],
    violations: list[dict[str, Any]],
) -> None:
    outstanding = prediction.get("outstanding_cents") or 0
    if outstanding <= 0:
        return
    invoices: dict[str, int] = defaultdict(int)
    for group in prediction.get("groups") or []:
        for allocation in group.get("allocations") or []:
            if allocation["record_id"] == allocation["invoice_id"]:
                invoices[allocation["invoice_id"]] += allocation["amount_cents"]
    if not invoices:
        violations.append(_violation(prediction, "partial_outstanding_mismatch", None))
        return
    expected = 0
    for invoice_id, allocated in invoices.items():
        expected += record_by_id[invoice_id]["amount_cents"] - allocated
    if expected != outstanding:
        violations.append(_violation(prediction, "partial_outstanding_mismatch", None))


def _check_discrepancy(
    prediction: dict[str, Any],
    record_by_id: dict[str, dict[str, Any]],
    violations: list[dict[str, Any]],
) -> None:
    claimed = prediction.get("discrepancy_cents") or 0
    if claimed <= 0:
        return
    records = [record_by_id[record_id] for record_id in prediction.get("record_ids") or []]
    banks = [record for record in records if record["source_type"] == SOURCE_BANK]
    invoices = [record for record in records if record["source_type"] == SOURCE_INVOICE]
    allocations = [item for group in prediction.get("groups") or [] for item in group.get("allocations") or []]
    if allocations:
        violations.append(_violation(prediction, "discrepancy_with_settlement", None))
    if len(banks) == 1 and len(invoices) == 1:
        actual = abs(banks[0]["amount_cents"] - invoices[0]["amount_cents"])
        if actual != claimed:
            violations.append(_violation(prediction, "discrepancy_amount_mismatch", banks[0]["record_id"]))
    elif len(invoices) >= 2:
        amounts = [record["amount_cents"] for record in invoices]
        if max(amounts) - min(amounts) != claimed:
            violations.append(_violation(prediction, "discrepancy_amount_mismatch", None))


def _check_ambiguous_shape(
    prediction: dict[str, Any],
    record_by_id: dict[str, dict[str, Any]],
    violations: list[dict[str, Any]],
) -> None:
    if not prediction.get("auto_resolved"):
        return
    records = [record_by_id[record_id] for record_id in prediction.get("record_ids") or []]
    invoices = [record for record in records if record["source_type"] == SOURCE_INVOICE]
    banks = [record for record in records if record["source_type"] == SOURCE_BANK]
    if len(invoices) < 2 or not banks:
        return
    same_amount = len({record["amount_cents"] for record in invoices}) == 1
    same_party = len({record["counterparty"] for record in invoices}) == 1
    bank_reference = banks[0]["reference"]
    identifies = bank_reference in {record["reference"] for record in invoices}
    allocations = [item for group in prediction.get("groups") or [] for item in group.get("allocations") or []]
    if same_amount and same_party and not identifies and allocations:
        violations.append(_violation(prediction, "unsupported_ambiguous_auto", banks[0]["record_id"]))


def _check_duplicate_counting(
    predictions: list[dict[str, Any]],
    record_by_id: dict[str, dict[str, Any]],
    allocated: dict[str, int],
    violations: list[dict[str, Any]],
) -> None:
    by_hash: dict[tuple[str, str], list[str]] = defaultdict(list)
    seen: set[str] = set()
    for prediction in predictions:
        for record_id in prediction.get("record_ids") or []:
            if record_id in seen:
                continue
            seen.add(record_id)
            record = record_by_id[record_id]
            by_hash[(record["source_type"], record["raw_row_hash"])].append(record_id)
    for record_ids in by_hash.values():
        used = [record_id for record_id in record_ids if allocated.get(record_id, 0) > 0]
        if len(used) > 1:
            violations.append(
                {
                    "code": "duplicate_counting",
                    "prediction_id": None,
                    "record_id": used[0],
                    "detail": "Identical source rows were both allocated.",
                }
            )


def _violation(prediction: dict[str, Any], code: str, record_id: str | None) -> dict[str, Any]:
    return {
        "code": code,
        "prediction_id": prediction.get("prediction_id"),
        "record_id": record_id,
        "detail": code.replace("_", " "),
    }
