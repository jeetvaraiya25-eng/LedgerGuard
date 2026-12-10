"""Evidence rules for authorization. Model agreement and matcher scores are not inputs."""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

from rapidfuzz.fuzz import token_set_ratio

from app.integrity.arithmetic import balanced, day_gap, directions_ok
from app.matching.config import MatchConfig
from app.matching.models import Allocation, Record
from app.matching.normalize import normalize_counterparty, normalize_reference

PARTIAL_MARKER = re.compile(r"\b(partial payment|part payment|instalment|installment)\b", re.IGNORECASE)
_PARTIAL_NEGATION = re.compile(
    r"\b(?:not|no|never|without|isn'?t|wasn'?t)\b(?:\W+\w+){0,6}\W+\b(?:partial payment|part payment|instalment|installment)\b",
    re.IGNORECASE,
)
_PARTIAL_CONTRADICTION = re.compile(
    r"\b(?:paid in full|payment in full|settled in full|balance is zero)\b",
    re.IGNORECASE,
)
_PARTIAL_UNRELATED = re.compile(
    r"\b(?:historical|previously settled|closed invoice|another invoice|different invoice|unrelated)\b",
    re.IGNORECASE,
)
_FOREIGN_INVOICE = re.compile(r"\bINV-[A-Z0-9]+\b", re.IGNORECASE)


@dataclass
class Assessment:
    verdict: str
    outcome: str
    eligible: bool
    passed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    rule_ids: list[str] = field(default_factory=list)
    outstanding_cents: int = 0
    discrepancy_cents: int = 0
    expected: dict = field(default_factory=dict)
    actual: dict = field(default_factory=dict)
    next_action: str = "human_review"


def assess(
    allocations: list[Allocation],
    records: dict[str, Record],
    free_ids: set[str],
    blocked_ids: set[str],
    config: MatchConfig,
    *,
    claimed_outstanding: int | None = None,
    claimed_discrepancy: int | None = None,
    require_verifier: bool = False,
    verifier_verdict: str | None = None,
) -> Assessment:
    structural = _structural(allocations, records, blocked_ids)
    if structural is not None:
        return structural
    pattern = _pattern(allocations, records, free_ids, config)
    if pattern.eligible and claimed_outstanding is not None and claimed_outstanding != pattern.outstanding_cents:
        pattern.failed.append("outstanding_claim")
        pattern.actual["outstanding_cents"] = pattern.outstanding_cents
        pattern.expected["outstanding_cents"] = claimed_outstanding
        pattern.eligible = False
        pattern.verdict = "FAIL"
        pattern.outcome = "REJECTED"
        pattern.next_action = "human_review"
    if pattern.eligible and claimed_discrepancy is not None and claimed_discrepancy != pattern.discrepancy_cents:
        pattern.failed.append("discrepancy_claim")
        pattern.eligible = False
        pattern.verdict = "FAIL"
        pattern.outcome = "REJECTED"
        pattern.next_action = "human_review"
    if pattern.eligible and require_verifier and verifier_verdict != "SUPPORTED":
        pattern.passed.append("financial_pattern")
        pattern.failed.append("verifier_required")
        pattern.eligible = False
        pattern.verdict = "INSUFFICIENT_EVIDENCE"
        pattern.outcome = "NEEDS_REVIEW"
        pattern.next_action = "human_review"
        pattern.warnings.append("verifier_is_not_proof")
    return pattern


def _structural(allocations: list[Allocation], records: dict[str, Record], blocked_ids: set[str]) -> Assessment | None:
    if not allocations:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["no_allocation"])
    seen: set[tuple[str, str, int]] = set()
    for allocation in allocations:
        key = (allocation.record_id, allocation.invoice_id, allocation.amount_cents)
        if key in seen:
            return _result("CONFLICTING_EVIDENCE", "REJECTED", False, failed=["repeated_allocation"])
        seen.add(key)
        if allocation.amount_cents <= 0:
            return _result("INVALID_PROPOSAL", "REJECTED", False, failed=["non_positive_allocation"])
        record = records.get(allocation.record_id)
        invoice = records.get(allocation.invoice_id)
        if record is None or invoice is None:
            return _result("INVALID_PROPOSAL", "REJECTED", False, failed=["unknown_record"])
        if invoice.source_type != "invoice":
            return _result("INVALID_PROPOSAL", "REJECTED", False, failed=["unknown_invoice"])
        if allocation.record_id in blocked_ids or allocation.invoice_id in blocked_ids:
            return _result("CONFLICTING_EVIDENCE", "REJECTED", False, failed=["blocked_record"])
    currencies = {records[item.record_id].currency for item in allocations}
    if len(currencies) != 1:
        return _result("FAIL", "REJECTED", False, failed=["currency"])
    if not balanced(allocations, records):
        return _result("FAIL", "REJECTED", False, failed=["unbalanced_sources"])
    endpoints = [records[item.record_id] for item in allocations]
    if not directions_ok(endpoints):
        return _result("FAIL", "REJECTED", False, failed=["direction"])
    needed: dict[str, int] = defaultdict(int)
    for allocation in allocations:
        needed[allocation.record_id] += allocation.amount_cents
        if needed[allocation.record_id] > records[allocation.record_id].amount_cents:
            return _result("FAIL", "REJECTED", False, failed=["over_allocation"])
    return None


def _pattern(allocations: list[Allocation], records: dict[str, Record], free_ids: set[str], config: MatchConfig) -> Assessment:
    by_invoice: dict[str, list[Allocation]] = defaultdict(list)
    for allocation in allocations:
        by_invoice[allocation.invoice_id].append(allocation)
    invoices = [records[invoice_id] for invoice_id in by_invoice]
    if len(invoices) == 1:
        return _single_invoice(invoices[0], by_invoice[invoices[0].record_id], records, free_ids, config)
    return _batch(allocations, records, free_ids, config)


def _single_invoice(invoice: Record, allocations: list[Allocation], records: dict[str, Record], free_ids: set[str], config: MatchConfig) -> Assessment:
    banks = _records_of(allocations, records, "bank_statement")
    ledgers = _records_of(allocations, records, "ledger")
    if not banks or not ledgers:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["missing_source"])
    if not _same_reference(banks + ledgers + [invoice]) or not _same_party(banks + ledgers + [invoice]):
        if _full_amount(banks, ledgers, invoice) and _same_reference(banks + ledgers + [invoice]):
            return _fuzzy(invoice, banks, ledgers, records, free_ids, config)
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["reference_or_party"])
    bank_total = _source_total(allocations, records, "bank_statement")
    ledger_total = _source_total(allocations, records, "ledger")
    if bank_total != ledger_total:
        return _result("FAIL", "REJECTED", False, failed=["cash_totals"])
    if bank_total == invoice.amount_cents and _uses_full_rows(allocations, records):
        if len(banks) == 1 and len(ledgers) == 1:
            return _one_to_one(invoice, banks[0], ledgers[0], records, free_ids, config)
        if len(banks) == 1 and len(ledgers) > 1:
            return _multi_ledger(invoice, banks[0], ledgers, records, free_ids, config)
        if len(banks) > 1:
            return _split(invoice, banks, ledgers, records, free_ids, config)
    if (
        len(banks) == 1
        and len(ledgers) == 1
        and bank_total < invoice.amount_cents
        and bank_total == banks[0].amount_cents == ledgers[0].amount_cents
    ):
        problem = _partial_problem(banks[0], ledgers[0], invoice)
        if problem == "partial_not_linked":
            return _result(
                "INSUFFICIENT_EVIDENCE",
                "NEEDS_REVIEW",
                False,
                failed=["partial_not_linked"],
                warnings=["partial_or_discrepancy"],
                outstanding=invoice.amount_cents - bank_total,
                discrepancy=invoice.amount_cents - bank_total,
            )
        if problem is None:
            if not _unique_shortfall(invoice, banks[0], records, free_ids):
                return _result("CONFLICTING_EVIDENCE", "NEEDS_REVIEW", False, failed=["competing_partial"])
            outstanding = invoice.amount_cents - bank_total
            return _result(
                "PASS",
                "RESOLVED_AUTO",
                True,
                passed=["explicit_partial", "integer_cents", "balanced_sources", "direction"],
                rule_ids=["explicit_partial"],
                outstanding=outstanding,
                expected={"outstanding_cents": outstanding, "allocated_cents": bank_total},
                actual={"outstanding_cents": outstanding, "allocated_cents": bank_total},
            )
    if bank_total < invoice.amount_cents:
        return _result(
            "INSUFFICIENT_EVIDENCE",
            "NEEDS_REVIEW",
            False,
            failed=["partial_without_explicit_evidence"],
            warnings=["partial_or_discrepancy"],
            outstanding=invoice.amount_cents - bank_total,
            discrepancy=invoice.amount_cents - bank_total,
        )
    return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["unsupported_shape"])


def _one_to_one(invoice: Record, bank: Record, ledger: Record, records: dict[str, Record], free_ids: set[str], config: MatchConfig) -> Assessment:
    bank_gap = day_gap(bank.booked_on, invoice.booked_on)
    ledger_gap = day_gap(ledger.booked_on, invoice.booked_on)
    if ledger_gap != 0 or bank_gap > config.date_window_days:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["date_window"])
    if _competitors(invoice, records, free_ids, {bank.record_id, ledger.record_id}, config, bank_gap):
        return _result("CONFLICTING_EVIDENCE", "NEEDS_REVIEW", False, failed=["competing_candidate"])
    rule = "same_day_reference" if bank_gap == 0 else "small_date_reference"
    return _result(
        "PASS",
        "RESOLVED_AUTO",
        True,
        passed=[rule, "integer_cents", "balanced_sources", "direction"],
        rule_ids=[rule],
    )


def _fuzzy(invoice: Record, banks: list[Record], ledgers: list[Record], records: dict[str, Record], free_ids: set[str], config: MatchConfig) -> Assessment:
    if len(banks) != 1 or len(ledgers) != 1:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["fuzzy_shape"])
    bank, ledger = banks[0], ledgers[0]
    if day_gap(bank.booked_on, invoice.booked_on) != 0 or day_gap(ledger.booked_on, invoice.booked_on) != 0:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["date_window"])
    if not _same_reference([bank, ledger, invoice]):
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["reference"])
    bank_score = _name_score(bank, invoice)
    ledger_score = _name_score(ledger, invoice)
    if bank_score < config.party_threshold or ledger_score < config.party_threshold:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["counterparty"])
    if _name_margin(invoice, records, free_ids, "bank_statement", bank, config) or _name_margin(invoice, records, free_ids, "ledger", ledger, config):
        return _result("CONFLICTING_EVIDENCE", "NEEDS_REVIEW", False, failed=["counterparty_margin"])
    return _result(
        "PASS",
        "RESOLVED_AUTO",
        True,
        passed=["fuzzy_counterparty", "integer_cents", "balanced_sources", "direction"],
        rule_ids=["fuzzy_counterparty"],
        expected={"bank_score_at_least": config.party_threshold, "ledger_score_at_least": config.party_threshold},
        actual={"bank_score": bank_score, "ledger_score": ledger_score},
    )


def _split(invoice: Record, banks: list[Record], ledgers: list[Record], records: dict[str, Record], free_ids: set[str], config: MatchConfig) -> Assessment:
    if not 2 <= len(banks) <= config.max_subset_size or len(banks) != len(ledgers):
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["split_shape"])
    used: set[str] = set()
    for bank in banks:
        options = [
            record
            for record in ledgers
            if record.record_id not in used and record.amount_cents == bank.amount_cents and day_gap(record.booked_on, bank.booked_on) <= config.date_window_days
        ]
        if len(options) != 1:
            return _result("CONFLICTING_EVIDENCE", "NEEDS_REVIEW", False, failed=["split_pairing"])
        used.add(options[0].record_id)
    parts = _cash_parts(invoice, records, free_ids, "bank_statement", config)
    if not _only_subset(parts, [record.record_id for record in banks], invoice.amount_cents, config):
        return _result("CONFLICTING_EVIDENCE", "NEEDS_REVIEW", False, failed=["split_not_unique"])
    return _result("PASS", "RESOLVED_AUTO", True, passed=["split_payment", "balanced_sources", "direction"], rule_ids=["split_payment"])


def _multi_ledger(invoice: Record, bank: Record, ledgers: list[Record], records: dict[str, Record], free_ids: set[str], config: MatchConfig) -> Assessment:
    if bank.amount_cents != invoice.amount_cents or not 2 <= len(ledgers) <= config.max_subset_size:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["multi_ledger_shape"])
    if any(day_gap(record.booked_on, invoice.booked_on) > config.date_window_days for record in [bank, *ledgers]):
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["date_window"])
    parts = _cash_parts(invoice, records, free_ids, "ledger", config)
    parts = [record for record in parts if record.amount_cents < invoice.amount_cents]
    if not _only_subset(parts, [record.record_id for record in ledgers], invoice.amount_cents, config):
        return _result("CONFLICTING_EVIDENCE", "NEEDS_REVIEW", False, failed=["multi_ledger_not_unique"])
    return _result("PASS", "RESOLVED_AUTO", True, passed=["multiple_ledger_entries", "balanced_sources", "direction"], rule_ids=["multiple_ledger_entries"])


def _batch(allocations: list[Allocation], records: dict[str, Record], free_ids: set[str], config: MatchConfig) -> Assessment:
    banks = _records_of(allocations, records, "bank_statement")
    ledgers = _records_of(allocations, records, "ledger")
    invoices = [records[item.invoice_id] for item in allocations if records[item.record_id].source_type == "invoice"]
    invoices = _unique_records(invoices)
    if len(banks) != 1 or len(ledgers) != 1 or len(invoices) < 2:
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["batch_shape"])
    bank, ledger = banks[0], ledgers[0]
    if bank.amount_cents != ledger.amount_cents or not _same_reference([bank, ledger]) or not _same_party([bank, ledger, *invoices]):
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["batch_evidence"])
    if any(day_gap(record.booked_on, bank.booked_on) != 0 for record in [ledger, *invoices]):
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["date_window"])
    if sum(record.amount_cents for record in invoices) != bank.amount_cents:
        return _result("FAIL", "REJECTED", False, failed=["batch_total"])
    if any(record.amount_cents >= bank.amount_cents for record in invoices):
        return _result("INSUFFICIENT_EVIDENCE", "NEEDS_REVIEW", False, failed=["batch_part"])
    candidates = [
        record
        for record in records.values()
        if record.record_id in free_ids
        and record.source_type == "invoice"
        and record.normalized_counterparty == bank.normalized_counterparty
        and record.currency == bank.currency
        and record.booked_on == bank.booked_on
        and record.amount_cents < bank.amount_cents
        and record.direction == invoices[0].direction
    ]
    if not _only_subset(candidates, [record.record_id for record in invoices], bank.amount_cents, config):
        return _result("CONFLICTING_EVIDENCE", "NEEDS_REVIEW", False, failed=["batch_not_unique"])
    return _result("PASS", "RESOLVED_AUTO", True, passed=["batched_payment", "balanced_sources", "direction"], rule_ids=["batched_payment"])


def _competitors(invoice: Record, records: dict[str, Record], free_ids: set[str], chosen: set[str], config: MatchConfig, bank_gap: int) -> bool:
    for record in records.values():
        if record.record_id not in free_ids or record.record_id in chosen or record.record_id == invoice.record_id:
            continue
        if record.currency != invoice.currency or record.amount_cents != invoice.amount_cents:
            continue
        if record.normalized_reference != invoice.normalized_reference or record.normalized_counterparty != invoice.normalized_counterparty:
            continue
        gap = day_gap(record.booked_on, invoice.booked_on)
        bank_direction = "debit" if invoice.direction == "credit" else "credit"
        ledger_direction = "credit" if invoice.direction == "credit" else "debit"
        if record.source_type == "ledger" and record.direction == ledger_direction and gap == 0:
            return True
        if record.source_type == "bank_statement" and record.direction == bank_direction:
            if bank_gap == 0 and gap == 0:
                return True
            if bank_gap > 0 and gap <= config.date_window_days:
                return True
    return False


def _name_margin(invoice: Record, records: dict[str, Record], free_ids: set[str], source: str, chosen: Record, config: MatchConfig) -> bool:
    scores = []
    for record in records.values():
        if record.record_id not in free_ids and record.record_id != chosen.record_id:
            continue
        if record.source_type != source or record.currency != invoice.currency:
            continue
        if record.amount_cents != invoice.amount_cents or record.normalized_reference != invoice.normalized_reference:
            continue
        if record.booked_on != invoice.booked_on:
            continue
        scores.append(_name_score(record, invoice))
    scores.sort(reverse=True)
    if not scores or scores[0] < config.party_threshold:
        return True
    return len(scores) > 1 and scores[0] - scores[1] < config.party_margin


def _cash_parts(invoice: Record, records: dict[str, Record], free_ids: set[str], source: str, config: MatchConfig) -> list[Record]:
    direction = "debit" if source == "bank_statement" and invoice.direction == "credit" else "credit"
    if source == "ledger":
        direction = "credit" if invoice.direction == "credit" else "debit"
    if source == "bank_statement" and invoice.direction == "debit":
        direction = "credit"
    return [
        record
        for record in records.values()
        if record.record_id in free_ids
        and record.source_type == source
        and record.direction == direction
        and record.currency == invoice.currency
        and record.normalized_reference == invoice.normalized_reference
        and record.normalized_counterparty == invoice.normalized_counterparty
        and record.amount_cents < invoice.amount_cents
        and day_gap(record.booked_on, invoice.booked_on) <= config.date_window_days
    ]


def _only_subset(candidates: list[Record], chosen_ids: list[str], target: int, config: MatchConfig) -> bool:
    ordered = sorted(candidates, key=lambda record: record.record_id)
    if len(ordered) > config.max_subset_candidates:
        return False
    found = 0
    checks = 0
    chosen = tuple(sorted(chosen_ids))
    saw_chosen = False
    for size in range(2, min(config.max_subset_size, len(ordered)) + 1):
        for combo in combinations(ordered, size):
            checks += 1
            if checks > config.max_subset_checks:
                return False
            if sum(record.amount_cents for record in combo) != target:
                continue
            found += 1
            if tuple(record.record_id for record in combo) == chosen:
                saw_chosen = True
            if found > 1:
                return False
    return saw_chosen and found == 1


def _partial_problem(bank: Record, ledger: Record, invoice: Record) -> str | None:
    """A partial phrase authorizes only when it belongs to this invoice.

    Negation, a different invoice token, historical wording, or a full-payment
    contradiction leaves the shortfall in review. The phrase on the invoice
    row alone is not evidence.
    """
    cash = (bank, ledger)
    if not any(PARTIAL_MARKER.search(record.description or "") for record in cash):
        return "partial_without_explicit_evidence"
    text = " ".join(record.description or "" for record in cash)
    if _PARTIAL_NEGATION.search(text) or _PARTIAL_CONTRADICTION.search(text) or _PARTIAL_UNRELATED.search(text):
        return "partial_not_linked"
    invoice_ref = normalize_reference(invoice.reference)
    mentioned = {normalize_reference(match.group(0)) for match in _FOREIGN_INVOICE.finditer(text)}
    if any(item != invoice_ref for item in mentioned):
        return "partial_not_linked"
    for record in cash:
        if PARTIAL_MARKER.search(record.description or "") and normalize_reference(record.reference) != invoice_ref:
            return "partial_not_linked"
    return None


def _unique_shortfall(invoice: Record, bank: Record, records: dict[str, Record], free_ids: set[str]) -> bool:
    others = [
        record
        for record in records.values()
        if record.record_id in free_ids
        and record.record_id != invoice.record_id
        and record.source_type == "invoice"
        and record.normalized_reference == invoice.normalized_reference
        and record.normalized_counterparty == invoice.normalized_counterparty
        and record.amount_cents > bank.amount_cents
    ]
    return len(others) <= 1


def _source_total(allocations: list[Allocation], records: dict[str, Record], source: str) -> int:
    return sum(item.amount_cents for item in allocations if records[item.record_id].source_type == source)


def _full_amount(banks: list[Record], ledgers: list[Record], invoice: Record) -> bool:
    return sum(record.amount_cents for record in banks) == invoice.amount_cents and sum(record.amount_cents for record in ledgers) == invoice.amount_cents


def _uses_full_rows(allocations: list[Allocation], records: dict[str, Record]) -> bool:
    needed: dict[str, int] = defaultdict(int)
    for allocation in allocations:
        needed[allocation.record_id] += allocation.amount_cents
    for record_id, amount in needed.items():
        record = records[record_id]
        if record.source_type != "invoice" and amount != record.amount_cents:
            return False
    return True


def _records_of(allocations: list[Allocation], records: dict[str, Record], source: str) -> list[Record]:
    return _unique_records(records[item.record_id] for item in allocations if records[item.record_id].source_type == source)


def _unique_records(records) -> list[Record]:
    found: dict[str, Record] = {}
    for record in records:
        found[record.record_id] = record
    return [found[record_id] for record_id in sorted(found)]


def _same_reference(records: list[Record]) -> bool:
    return len({normalize_reference(record.reference) for record in records}) == 1


def _same_party(records: list[Record]) -> bool:
    return len({normalize_counterparty(record.counterparty) for record in records}) == 1


def _name_score(record: Record, invoice: Record) -> float:
    if record.normalized_counterparty == invoice.normalized_counterparty:
        return 100.0
    return float(token_set_ratio(record.normalized_counterparty, invoice.normalized_counterparty))


def _result(
    verdict: str,
    outcome: str,
    eligible: bool,
    *,
    passed: list[str] | None = None,
    failed: list[str] | None = None,
    warnings: list[str] | None = None,
    rule_ids: list[str] | None = None,
    outstanding: int = 0,
    discrepancy: int = 0,
    expected: dict | None = None,
    actual: dict | None = None,
) -> Assessment:
    return Assessment(
        verdict=verdict,
        outcome=outcome,
        eligible=eligible,
        passed=list(passed or []),
        failed=list(failed or []),
        warnings=list(warnings or []),
        rule_ids=list(rule_ids or []),
        outstanding_cents=outstanding,
        discrepancy_cents=discrepancy,
        expected=dict(expected or {}),
        actual=dict(actual or {}),
        next_action="authorize" if eligible else "human_review",
    )
