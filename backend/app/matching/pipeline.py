"""Deterministic reconciliation pipeline.

Order, and why:
1. Validate and normalize. Nothing is matched yet.
2. Exact duplicate clusters. Identical hashes are removed before one-to-one matching
   so two copies cannot both be paid.
3. Unique exact trios, including references that differ only by punctuation.
4. Unique small-date trios inside the configured window.
5. Unique fuzzy-counterparty trios that share a normalized reference.
6. Unique split, multi-ledger, and batch settlements.
7. Supported exceptions: wide date gaps, ambiguity, conflicting references, missing sources.
8. Partial-payment versus amount-gap clusters are escalated with both hypotheses.
   Those two shapes are the same three rows, so neither is auto-resolved.
   The observed shortfall is recorded. Outstanding is not confirmed.
9. A unique cash overpayment is escalated with the observed overage. Nothing is allocated.
10. Anything left is escalated one record at a time.

A later stage cannot commit a record an earlier stage already consumed.
Competing proposals in the same stage are all refused.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Any

from rapidfuzz.fuzz import token_set_ratio

from app.currency import format_minor

from app.matching.books import Books, cash_directions
from app.matching.config import MatchConfig
from app.matching.evidence import pack_evidence
from app.matching.index import Index, within_days
from app.matching.models import Allocation, Decision, MatchOutcome, Record
from app.matching.validate import load_records


@dataclass
class _Proposal:
    record_ids: list[str]
    allocations: list[Allocation]
    decision: Decision


@dataclass
class _Run:
    config: MatchConfig
    records: list[Record]
    by_id: dict[str, Record]
    index: Index
    books: Books
    decisions: list[Decision] = field(default_factory=list)
    investigations: list[dict[str, Any]] = field(default_factory=list)
    lookups: int = 0
    subset_checks: int = 0
    budget_exhausted: int = 0
    limit_unresolved: int = 0
    held: set[str] = field(default_factory=set)

    def free(self, record: Record) -> bool:
        return not self.books.consumed(record.record_id) and record.record_id not in self.held

    def free_of(self, source: str) -> list[Record]:
        return [record for record in self.records if record.source_type == source and self.free(record)]


def reconcile(
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    config: MatchConfig | None = None,
) -> MatchOutcome:
    active = config or MatchConfig()
    records = load_records(bank, ledger, invoices, active)
    run = _Run(
        config=active,
        records=records,
        by_id={record.record_id: record for record in records},
        index=Index(records),
        books=Books(records),
    )
    _duplicates(run)
    _commit_many(run, _exact_trios(run, date_slack=0, rule_id="exact_trio"))
    _commit_many(run, _exact_trios(run, date_slack=active.date_window_days, rule_id="small_date"))
    _commit_many(run, _fuzzy_parties(run))
    _commit_many(run, _splits_and_multi(run))
    _commit_many(run, _batches(run))
    _consume_decisions(run, _date_gaps(run))
    _consume_decisions(run, _ambiguous(run))
    _consume_decisions(run, _conflicting(run))
    _consume_decisions(run, _missing(run))
    _consume_decisions(run, _partial_or_gap(run))
    _consume_decisions(run, _overpayment(run))
    _escalate_rest(run)
    decisions = sorted(run.decisions, key=lambda item: item.record_ids)
    auto = sum(1 for item in decisions if item.auto_resolved)
    return MatchOutcome(
        decisions=decisions,
        investigations=run.investigations,
        stats={
            "auto_resolved": auto,
            "candidate_lookups": run.lookups,
            "decisions": len(decisions),
            "escalated": len(decisions) - auto,
            "records": len(records),
            "search_budget_exhausted": run.budget_exhausted,
            "search_limit_unresolved": run.limit_unresolved,
            "subset_checks": run.subset_checks,
        },
        config={
            "currencies": list(active.currencies),
            "date_exception_max_days": active.date_exception_max_days,
            "date_window_days": active.date_window_days,
            "max_subset_candidates": active.max_subset_candidates,
            "max_subset_checks": active.max_subset_checks,
            "max_subset_size": active.max_subset_size,
            "party_margin": active.party_margin,
            "party_threshold": active.party_threshold,
        },
    )


def _duplicates(run: _Run) -> None:
    clusters: dict[tuple[str, str], list[Record]] = defaultdict(list)
    for record in run.records:
        clusters[(record.source_type, record.raw_row_hash)].append(record)
    for (source, _digest), group in sorted(clusters.items()):
        if len(group) < 2:
            continue
        copies = sorted(group, key=lambda record: record.record_id)
        if len(copies) != 2 or source == "invoice":
            _consume_decisions(run, [_review_duplicate(run, copies, "duplicate cluster is not a pair of cash rows")])
            continue
        settled = _duplicate_with_counterparts(run, copies)
        if settled is None:
            _consume_decisions(run, [_review_duplicate(run, copies, "duplicate rows have no unique counterpart")])
        else:
            _consume_decisions(run, [settled])


def _duplicate_with_counterparts(run: _Run, copies: list[Record]) -> Decision | None:
    sample = copies[0]
    if sample.source_type == "bank_statement":
        exception = "duplicate_bank"
        invoice_direction = "credit" if sample.direction == "debit" else "debit"
        ledger_need = "credit" if sample.direction == "debit" else "debit"
        pairs = (("ledger", ledger_need), ("invoice", invoice_direction))
    else:
        exception = "duplicate_ledger"
        invoice_direction = "credit" if sample.direction == "credit" else "debit"
        bank_need = "debit" if sample.direction == "credit" else "credit"
        pairs = (("bank_statement", bank_need), ("invoice", invoice_direction))
    found: list[Record] = []
    for source, direction in pairs:
        matches = [
            record
            for record in run.index.by_reference(sample.currency, source, sample.normalized_reference)
            if run.free(record)
            and record.amount_cents == sample.amount_cents
            and record.normalized_counterparty == sample.normalized_counterparty
            and record.booked_on == sample.booked_on
            and record.direction == direction
            and record.record_id not in {item.record_id for item in copies}
        ]
        run.lookups += 1
        if len(matches) != 1:
            return None
        found.append(matches[0])
    invoice = next(record for record in found if record.source_type == "invoice")
    allocations = [Allocation(record.record_id, invoice.record_id, record.amount_cents) for record in found]
    everyone = copies + found
    return _decision(
        run,
        everyone,
        allocations,
        disposition="exception",
        lifecycle="escalated",
        auto_resolved=False,
        review_required=True,
        exception_type=exception,
        duplicate_record_ids=[record.record_id for record in copies],
        counted_once_cents=sample.amount_cents,
        rule_id=exception,
        explanation=(
            f"Rule {exception}. Two {sample.source_type} rows share one raw-row hash. "
            "Neither copy is allocated. The other sources are allocated once for "
            f"{format_minor(sample.amount_cents, sample.currency)}."
        ),
    )


def _review_duplicate(run: _Run, copies: list[Record], reason: str) -> Decision:
    return _decision(
        run,
        copies,
        [],
        disposition="needs_review",
        lifecycle="escalated",
        auto_resolved=False,
        review_required=True,
        exception_type=None,
        duplicate_record_ids=[record.record_id for record in copies],
        candidate_record_ids=[record.record_id for record in copies],
        rule_id="duplicate_review",
        explanation=f"Rule duplicate_review. {reason}. No copy is allocated and no survivor is chosen.",
        investigation=_investigation(
            "duplicate_review",
            copies,
            [reason],
            [],
        ),
    )


def _exact_trios(run: _Run, date_slack: int, rule_id: str) -> list[_Proposal]:
    proposals: list[_Proposal] = []
    for invoice in run.free_of("invoice"):
        banks = _aligned(run, invoice, "bank_statement", date_slack, party_equal=True)
        ledgers = _aligned(run, invoice, "ledger", date_slack, party_equal=True)
        if date_slack == 0:
            banks = [record for record in banks if record.booked_on == invoice.booked_on]
            ledgers = [record for record in ledgers if record.booked_on == invoice.booked_on]
        else:
            banks = [record for record in banks if 0 < within_days(record.booked_on, invoice.booked_on) <= date_slack]
            ledgers = [record for record in ledgers if record.booked_on == invoice.booked_on]
        if len(banks) != 1 or len(ledgers) != 1:
            if len(banks) > 1 or len(ledgers) > 1:
                _note_competition(run, [invoice, *banks, *ledgers], rule_id)
            continue
        group = [banks[0], ledgers[0], invoice]
        if len({record.record_id for record in group}) != 3:
            continue
        name = "normalized_reference" if _refs_differ(group) and rule_id == "exact_trio" else rule_id
        proposals.append(_proposal(run, group, _full_allocations(group, invoice), name, _explain_match(name, group)))
    return proposals


def _fuzzy_parties(run: _Run) -> list[_Proposal]:
    proposals: list[_Proposal] = []
    for invoice in run.free_of("invoice"):
        banks = _score_parties(run, invoice, "bank_statement")
        ledgers = _score_parties(run, invoice, "ledger")
        if _too_close(run, banks) or _too_close(run, ledgers):
            _note_competition(run, [invoice, *[record for _score, record in banks[:2]], *[record for _score, record in ledgers[:2]]], "fuzzy_counterparty")
            continue
        if not banks or not ledgers:
            continue
        if banks[0][0] < run.config.party_threshold or ledgers[0][0] < run.config.party_threshold:
            continue
        group = [banks[0][1], ledgers[0][1], invoice]
        scores = {"bank_token_set_ratio": banks[0][0], "ledger_token_set_ratio": ledgers[0][0]}
        proposals.append(
            _proposal(
                run,
                group,
                _full_allocations(group, invoice),
                "fuzzy_counterparty",
                _explain_match("fuzzy_counterparty", group) + f" Token set ratios {scores['bank_token_set_ratio']:.2f} and {scores['ledger_token_set_ratio']:.2f}.",
                scores,
            )
        )
    return proposals


def _splits_and_multi(run: _Run) -> list[_Proposal]:
    proposals: list[_Proposal] = []
    for invoice in run.free_of("invoice"):
        bank_direction, ledger_direction = cash_directions(invoice.direction)
        banks = _cash_parts(run, invoice, "bank_statement", bank_direction)
        ledgers = _cash_parts(run, invoice, "ledger", ledger_direction)
        if len(banks) > run.config.max_subset_candidates or len(ledgers) > run.config.max_subset_candidates:
            run.limit_unresolved += 1
            _note_competition(run, [invoice, *banks, *ledgers], "subset_limit")
            continue
        full_bank = [record for record in banks if record.amount_cents == invoice.amount_cents]
        part_banks = [record for record in banks if record.amount_cents < invoice.amount_cents]
        full_ledger = [record for record in ledgers if record.amount_cents == invoice.amount_cents]
        part_ledgers = [record for record in ledgers if record.amount_cents < invoice.amount_cents]
        if len(full_bank) == 1 and not full_ledger and part_ledgers:
            chosen, status = _one_subset(run, part_ledgers, invoice.amount_cents)
            if status == "one" and chosen is not None:
                group = [full_bank[0], *chosen, invoice]
                allocations = [Allocation(full_bank[0].record_id, invoice.record_id, invoice.amount_cents)]
                allocations.extend(Allocation(record.record_id, invoice.record_id, record.amount_cents) for record in chosen)
                allocations.append(Allocation(invoice.record_id, invoice.record_id, invoice.amount_cents))
                proposals.append(_proposal(run, group, allocations, "multiple_ledger_entries", _explain_match("multiple_ledger_entries", group)))
            elif status in {"many", "budget"}:
                _note_competition(run, [invoice, full_bank[0], *part_ledgers], "multiple_ledger_entries")
            continue
        if full_bank or len(part_banks) < 2:
            continue
        chosen, status = _one_subset(run, part_banks, invoice.amount_cents)
        if status != "one" or chosen is None:
            if status in {"many", "budget"}:
                _note_competition(run, [invoice, *part_banks, *part_ledgers], "split_payment")
            continue
        paired: list[Record] = []
        used: set[str] = set()
        ok = True
        for bank in chosen:
            options = [
                record
                for record in part_ledgers
                if record.record_id not in used
                and record.amount_cents == bank.amount_cents
                and record.booked_on == bank.booked_on
            ]
            if not options:
                options = [
                    record
                    for record in part_ledgers
                    if record.record_id not in used
                    and record.amount_cents == bank.amount_cents
                    and within_days(record.booked_on, bank.booked_on) <= run.config.date_window_days
                ]
            if len(options) != 1:
                ok = False
                break
            used.add(options[0].record_id)
            paired.append(options[0])
        if not ok:
            _note_competition(run, [invoice, *chosen, *part_ledgers], "split_payment")
            continue
        group = [*chosen, *paired, invoice]
        allocations = [Allocation(record.record_id, invoice.record_id, record.amount_cents) for record in [*chosen, *paired]]
        allocations.append(Allocation(invoice.record_id, invoice.record_id, invoice.amount_cents))
        proposals.append(_proposal(run, group, allocations, "split_payment", _explain_match("split_payment", group)))
    return proposals


def _batches(run: _Run) -> list[_Proposal]:
    proposals: list[_Proposal] = []
    for bank in run.free_of("bank_statement"):
        invoice_direction = "credit" if bank.direction == "debit" else "debit"
        ledger_direction = "credit" if bank.direction == "debit" else "debit"
        ledgers = [
            record
            for record in run.index.by_reference(bank.currency, "ledger", bank.normalized_reference)
            if run.free(record)
            and record.amount_cents == bank.amount_cents
            and record.normalized_counterparty == bank.normalized_counterparty
            and record.direction == ledger_direction
            and record.booked_on == bank.booked_on
        ]
        run.lookups += 1
        if len(ledgers) != 1:
            continue
        invoices = [
            record
            for record in run.index.by_party_name(bank.currency, "invoice", bank.normalized_counterparty)
            if run.free(record)
            and record.direction == invoice_direction
            and record.amount_cents < bank.amount_cents
            and record.booked_on == bank.booked_on
        ]
        run.lookups += 1
        if len(invoices) > run.config.max_subset_candidates:
            run.limit_unresolved += 1
            _note_competition(run, [bank, ledgers[0], *invoices], "batched_payment")
            continue
        equal_invoice = [
            record
            for record in run.free_of("invoice")
            if record.amount_cents == bank.amount_cents
            and record.normalized_reference == bank.normalized_reference
            and record.normalized_counterparty == bank.normalized_counterparty
        ]
        if equal_invoice:
            continue
        chosen, status = _one_subset(run, invoices, bank.amount_cents)
        if status != "one" or chosen is None:
            if status in {"many", "budget"}:
                _note_competition(run, [bank, ledgers[0], *invoices], "batched_payment")
            continue
        allocations: list[Allocation] = []
        for invoice in chosen:
            allocations.append(Allocation(bank.record_id, invoice.record_id, invoice.amount_cents))
            allocations.append(Allocation(ledgers[0].record_id, invoice.record_id, invoice.amount_cents))
            allocations.append(Allocation(invoice.record_id, invoice.record_id, invoice.amount_cents))
        group = [bank, ledgers[0], *chosen]
        proposals.append(_proposal(run, group, allocations, "batched_payment", _explain_match("batched_payment", group)))
    return proposals


def _date_gaps(run: _Run) -> list[Decision]:
    found: list[Decision] = []
    for invoice in run.free_of("invoice"):
        banks = [
            record
            for record in _aligned(run, invoice, "bank_statement", run.config.date_exception_max_days, party_equal=True)
            if run.config.date_window_days < within_days(record.booked_on, invoice.booked_on) <= run.config.date_exception_max_days
        ]
        ledgers = [record for record in _aligned(run, invoice, "ledger", 0, party_equal=True) if record.booked_on == invoice.booked_on]
        if len(banks) != 1 or len(ledgers) != 1:
            continue
        group = [banks[0], ledgers[0], invoice]
        gap = within_days(banks[0].booked_on, invoice.booked_on)
        found.append(
            _decision(
                run,
                group,
                [],
                disposition="exception",
                lifecycle="escalated",
                auto_resolved=False,
                review_required=True,
                exception_type="date_discrepancy",
                rule_id="date_discrepancy",
                explanation=f"Rule date_discrepancy. The bank date is {gap} days from the invoice, outside the {run.config.date_window_days}-day auto window. No settlement is allocated.",
            )
        )
    return found


def _ambiguous(run: _Run) -> list[Decision]:
    found: list[Decision] = []
    used: set[str] = set()
    for bank in run.free_of("bank_statement"):
        if bank.record_id in used:
            continue
        ledgers = [
            record
            for record in run.index.by_reference(bank.currency, "ledger", bank.normalized_reference)
            if run.free(record)
            and record.amount_cents == bank.amount_cents
            and record.normalized_counterparty == bank.normalized_counterparty
            and record.booked_on == bank.booked_on
            and record.direction == ("credit" if bank.direction == "debit" else "debit")
        ]
        run.lookups += 1
        if len(ledgers) != 1:
            continue
        invoice_direction = "credit" if bank.direction == "debit" else "debit"
        invoices = [
            record
            for record in run.index.by_party_name(bank.currency, "invoice", bank.normalized_counterparty)
            if run.free(record)
            and record.amount_cents == bank.amount_cents
            and record.booked_on == bank.booked_on
            and record.direction == invoice_direction
            and record.normalized_reference != bank.normalized_reference
        ]
        run.lookups += 1
        if len(invoices) < 2:
            continue
        group = [bank, ledgers[0], *invoices]
        if any(record.record_id in used for record in group):
            continue
        used.update(record.record_id for record in group)
        found.append(
            _decision(
                run,
                group,
                [],
                disposition="needs_review",
                lifecycle="escalated",
                auto_resolved=False,
                review_required=True,
                exception_type="ambiguous",
                candidate_record_ids=[record.record_id for record in group],
                rule_id="ambiguous",
                explanation="Rule ambiguous. One cash pair matches none of the equal invoices by reference. No invoice is chosen.",
                investigation=_investigation("ambiguous", group, ["multiple equal invoices share the counterparty and amount"], []),
            )
        )
    return found


def _conflicting(run: _Run) -> list[Decision]:
    found: list[Decision] = []
    used: set[str] = set()
    for bank in run.free_of("bank_statement"):
        if bank.record_id in used:
            continue
        invoice_direction = "credit" if bank.direction == "debit" else "debit"
        invoices = [
            record
            for record in run.index.by_party_name(bank.currency, "invoice", bank.normalized_counterparty)
            if run.free(record) and record.booked_on == bank.booked_on and record.direction == invoice_direction
        ]
        run.lookups += 1
        by_ref = [record for record in invoices if record.normalized_reference == bank.normalized_reference and record.amount_cents != bank.amount_cents]
        by_amount = [record for record in invoices if record.amount_cents == bank.amount_cents and record.normalized_reference != bank.normalized_reference]
        if len(by_ref) != 1 or len(by_amount) != 1:
            continue
        ledger_direction = "credit" if bank.direction == "debit" else "debit"
        ledgers = [
            record
            for record in run.index.by_reference(bank.currency, "ledger", by_amount[0].normalized_reference)
            if run.free(record)
            and record.amount_cents == by_amount[0].amount_cents
            and record.normalized_counterparty == bank.normalized_counterparty
            and record.booked_on == bank.booked_on
            and record.direction == ledger_direction
        ]
        run.lookups += 1
        if len(ledgers) != 1:
            continue
        group = [bank, ledgers[0], by_amount[0], by_ref[0]]
        if any(record.record_id in used for record in group):
            continue
        used.update(record.record_id for record in group)
        gap = abs(by_ref[0].amount_cents - by_amount[0].amount_cents)
        found.append(
            _decision(
                run,
                group,
                [],
                disposition="needs_review",
                lifecycle="escalated",
                auto_resolved=False,
                review_required=True,
                exception_type="conflicting_evidence",
                candidate_record_ids=[record.record_id for record in group],
                discrepancy_cents=gap,
                rule_id="conflicting_evidence",
                explanation=f"Rule conflicting_evidence. The bank amount matches one invoice and the bank reference matches the other. The gap is {format_minor(gap, bank.currency)}. No settlement is allocated.",
                investigation=_investigation("conflicting_evidence", group, ["amount and reference point at different invoices"], []),
            )
        )
    return found


def _missing(run: _Run) -> list[Decision]:
    found: list[Decision] = []
    occupied_refs = {
        source: {record.normalized_reference for record in run.records if record.source_type == source}
        for source in ("bank_statement", "ledger", "invoice")
    }
    patterns = (
        ("missing_bank", "ledger", "invoice", "bank_statement"),
        ("missing_ledger", "bank_statement", "invoice", "ledger"),
        ("missing_invoice", "bank_statement", "ledger", "invoice"),
    )
    used: set[str] = set()
    for exception, left_source, right_source, absent in patterns:
        for left in run.free_of(left_source):
            if left.record_id in used:
                continue
            if left.normalized_reference in occupied_refs[absent]:
                continue
            rights = [
                record
                for record in run.index.by_reference(left.currency, right_source, left.normalized_reference)
                if run.free(record)
                and record.record_id not in used
                and record.amount_cents == left.amount_cents
                and record.normalized_counterparty == left.normalized_counterparty
                and record.booked_on == left.booked_on
                and _pair_directions(left, record)
            ]
            run.lookups += 1
            if len(rights) != 1:
                continue
            group = [left, rights[0]]
            used.update(record.record_id for record in group)
            found.append(
                _decision(
                    run,
                    group,
                    [],
                    disposition="exception",
                    lifecycle="escalated",
                    auto_resolved=False,
                    review_required=True,
                    exception_type=exception,
                    rule_id=exception,
                    explanation=f"Rule {exception}. The other two sources agree and no {absent} row carries that reference. No partner was invented.",
                )
            )
    return found


def _partial_or_gap(run: _Run) -> list[Decision]:
    found: list[Decision] = []
    used: set[str] = set()
    for invoice in run.free_of("invoice"):
        if invoice.record_id in used:
            continue
        bank_direction, ledger_direction = cash_directions(invoice.direction)
        banks = [
            record
            for record in run.index.by_reference(invoice.currency, "bank_statement", invoice.normalized_reference)
            if run.free(record)
            and record.booked_on == invoice.booked_on
            and record.normalized_counterparty == invoice.normalized_counterparty
            and record.direction == bank_direction
            and record.amount_cents < invoice.amount_cents
        ]
        run.lookups += 1
        if len(banks) != 1:
            continue
        ledgers = [
            record
            for record in run.index.by_reference(invoice.currency, "ledger", invoice.normalized_reference)
            if run.free(record)
            and record.booked_on == invoice.booked_on
            and record.normalized_counterparty == invoice.normalized_counterparty
            and record.direction == ledger_direction
            and record.amount_cents == banks[0].amount_cents
        ]
        run.lookups += 1
        if len(ledgers) != 1:
            continue
        group = [banks[0], ledgers[0], invoice]
        if any(record.record_id in used for record in group):
            continue
        used.update(record.record_id for record in group)
        gap = invoice.amount_cents - banks[0].amount_cents
        reason = (
            f"Cash rows are {format_minor(banks[0].amount_cents, invoice.currency)} and the invoice is {format_minor(invoice.amount_cents, invoice.currency)}. "
            "That can be a partial settlement with an outstanding balance or an amount discrepancy. "
            "The engine does not choose."
        )
        investigation = _investigation(
            "partial_or_amount_discrepancy",
            group,
            [reason],
            [
                {"rule_id": "partial_payment", "outstanding_cents": gap, "allocated_cents": banks[0].amount_cents},
                {"rule_id": "amount_discrepancy", "discrepancy_cents": gap},
            ],
            detected_discrepancy_cents=gap,
        )
        found.append(
            _decision(
                run,
                group,
                [],
                disposition="needs_review",
                lifecycle="escalated",
                auto_resolved=False,
                review_required=True,
                candidate_record_ids=[record.record_id for record in group],
                discrepancy_cents=gap,
                rule_id="partial_or_amount_discrepancy",
                explanation=(
                    "Rule partial_or_amount_discrepancy. "
                    + reason
                    + f" The observed settlement shortfall is {format_minor(gap, invoice.currency)}. No settlement is authorized."
                ),
                investigation=investigation,
            )
        )
    return found


def _overpayment(run: _Run) -> list[Decision]:
    found: list[Decision] = []
    used: set[str] = set()
    for invoice in run.free_of("invoice"):
        if invoice.record_id in used:
            continue
        bank_direction, ledger_direction = cash_directions(invoice.direction)
        banks = [
            record
            for record in run.index.by_reference(invoice.currency, "bank_statement", invoice.normalized_reference)
            if run.free(record)
            and record.booked_on == invoice.booked_on
            and record.normalized_counterparty == invoice.normalized_counterparty
            and record.direction == bank_direction
            and record.amount_cents > invoice.amount_cents
        ]
        run.lookups += 1
        if len(banks) != 1:
            continue
        ledgers = [
            record
            for record in run.index.by_reference(invoice.currency, "ledger", invoice.normalized_reference)
            if run.free(record)
            and record.booked_on == invoice.booked_on
            and record.normalized_counterparty == invoice.normalized_counterparty
            and record.direction == ledger_direction
            and record.amount_cents == banks[0].amount_cents
        ]
        run.lookups += 1
        if len(ledgers) != 1:
            continue
        group = [banks[0], ledgers[0], invoice]
        if any(record.record_id in used for record in group):
            continue
        used.update(record.record_id for record in group)
        gap = banks[0].amount_cents - invoice.amount_cents
        reason = (
            f"Cash rows are {format_minor(banks[0].amount_cents, invoice.currency)} and the invoice is {format_minor(invoice.amount_cents, invoice.currency)}. "
            f"The observed overpayment is {format_minor(gap, invoice.currency)}. No settlement is authorized."
        )
        investigation = _investigation(
            "amount_overpayment",
            group,
            [reason],
            [{"rule_id": "amount_overpayment", "discrepancy_cents": gap}],
            detected_discrepancy_cents=gap,
        )
        found.append(
            _decision(
                run,
                group,
                [],
                disposition="needs_review",
                lifecycle="escalated",
                auto_resolved=False,
                review_required=True,
                candidate_record_ids=[record.record_id for record in group],
                discrepancy_cents=gap,
                rule_id="amount_overpayment",
                explanation="Rule amount_overpayment. " + reason,
                investigation=investigation,
            )
        )
    return found


def _escalate_rest(run: _Run) -> None:
    for record in run.records:
        if run.books.consumed(record.record_id):
            continue
        investigation = _investigation(
            "unresolved",
            [record],
            ["No unique, supported settlement or confirmed exception was found."],
            [],
        )
        _consume_decisions(
            run,
            [
                _decision(
                    run,
                    [record],
                    [],
                    disposition="needs_review",
                    lifecycle="escalated",
                    auto_resolved=False,
                    review_required=True,
                    candidate_record_ids=[record.record_id],
                    rule_id="unresolved",
                    explanation="Rule unresolved. The record is escalated. No settlement is allocated.",
                    investigation=investigation,
                )
            ],
        )


def _aligned(run: _Run, invoice: Record, source: str, date_slack: int, party_equal: bool) -> list[Record]:
    bank_direction, ledger_direction = cash_directions(invoice.direction)
    direction = bank_direction if source == "bank_statement" else ledger_direction
    run.lookups += 1
    found = []
    for record in run.index.by_reference(invoice.currency, source, invoice.normalized_reference):
        if not run.free(record):
            continue
        if record.amount_cents != invoice.amount_cents or record.direction != direction:
            continue
        if party_equal and record.normalized_counterparty != invoice.normalized_counterparty:
            continue
        if within_days(record.booked_on, invoice.booked_on) > max(date_slack, 0):
            continue
        found.append(record)
    return found


def _score_parties(run: _Run, invoice: Record, source: str) -> list[tuple[float, Record]]:
    bank_direction, ledger_direction = cash_directions(invoice.direction)
    direction = bank_direction if source == "bank_statement" else ledger_direction
    run.lookups += 1
    scored = []
    for record in run.index.by_reference(invoice.currency, source, invoice.normalized_reference):
        if not run.free(record) or record.booked_on != invoice.booked_on:
            continue
        if record.amount_cents != invoice.amount_cents or record.direction != direction:
            continue
        if record.normalized_counterparty == invoice.normalized_counterparty:
            score = 100.0
        else:
            score = float(token_set_ratio(record.normalized_counterparty, invoice.normalized_counterparty))
        scored.append((score, record))
    scored.sort(key=lambda item: (-item[0], item[1].record_id))
    return scored


def _too_close(run: _Run, scored: list[tuple[float, Record]]) -> bool:
    if len(scored) < 2:
        return False
    return scored[0][0] >= run.config.party_threshold and scored[0][0] - scored[1][0] < run.config.party_margin


def _cash_parts(run: _Run, invoice: Record, source: str, direction: str) -> list[Record]:
    run.lookups += 1
    return [
        record
        for record in run.index.by_reference(invoice.currency, source, invoice.normalized_reference)
        if run.free(record)
        and record.direction == direction
        and record.normalized_counterparty == invoice.normalized_counterparty
        and within_days(record.booked_on, invoice.booked_on) <= run.config.date_window_days
    ]


def _one_subset(run: _Run, records: list[Record], target: int) -> tuple[list[Record] | None, str]:
    found: list[list[Record]] = []
    checks = 0
    ordered = sorted(records, key=lambda record: record.record_id)
    for size in range(2, min(run.config.max_subset_size, len(ordered)) + 1):
        for combo in combinations(ordered, size):
            checks += 1
            if checks > run.config.max_subset_checks:
                run.subset_checks += checks
                run.budget_exhausted += 1
                return None, "budget"
            if sum(record.amount_cents for record in combo) == target:
                found.append(list(combo))
                if len(found) > 1:
                    run.subset_checks += checks
                    return None, "many"
    run.subset_checks += checks
    if len(found) == 1:
        return found[0], "one"
    return None, "none"


def _commit_many(run: _Run, proposals: list[_Proposal]) -> None:
    buckets: dict[str, list[_Proposal]] = defaultdict(list)
    for proposal in proposals:
        for record_id in proposal.record_ids:
            buckets[record_id].append(proposal)
    blocked: set[int] = set()
    for record_id, group in buckets.items():
        if len(group) > 1 or run.books.consumed(record_id):
            for proposal in group:
                blocked.add(id(proposal))
    for proposal in sorted(proposals, key=lambda item: item.record_ids):
        if id(proposal) in blocked or any(record_id in run.held for record_id in proposal.record_ids):
            _note_competition(run, [run.by_id[record_id] for record_id in proposal.record_ids], proposal.decision.rule_id)
            continue
        if run.books.commit(proposal.record_ids, proposal.allocations):
            run.decisions.append(proposal.decision)


def _consume_decisions(run: _Run, decisions: list[Decision]) -> None:
    for decision in sorted(decisions, key=lambda item: item.record_ids):
        if any(run.books.consumed(record_id) or record_id in run.held for record_id in decision.record_ids):
            continue
        if run.books.commit(decision.record_ids, _allocations_of(decision)):
            run.decisions.append(decision)
            if decision.investigation is not None:
                run.investigations.append(decision.investigation)


def _proposal(run: _Run, records: list[Record], allocations: list[Allocation], rule_id: str, explanation: str, scores: dict[str, Any] | None = None) -> _Proposal:
    decision = _decision(
        run,
        records,
        allocations,
        disposition="matched",
        lifecycle="resolved",
        auto_resolved=True,
        review_required=False,
        rule_id=rule_id,
        explanation=explanation,
        scores=scores,
    )
    return _Proposal(record_ids=sorted(record.record_id for record in records), allocations=allocations, decision=decision)


def _decision(
    run: _Run,
    records: list[Record],
    allocations: list[Allocation],
    *,
    disposition: str,
    lifecycle: str,
    auto_resolved: bool,
    review_required: bool,
    rule_id: str,
    explanation: str,
    exception_type: str | None = None,
    duplicate_record_ids: list[str] | None = None,
    candidate_record_ids: list[str] | None = None,
    counted_once_cents: int = 0,
    outstanding_cents: int = 0,
    discrepancy_cents: int = 0,
    investigation: dict[str, Any] | None = None,
    scores: dict[str, Any] | None = None,
) -> Decision:
    record_ids = sorted({record.record_id for record in records})
    groups: list[dict[str, Any]] = []
    if disposition != "needs_review" or allocations or (exception_type or "").startswith("missing") or exception_type == "date_discrepancy" or (duplicate_record_ids and allocations):
        groups = [
            {
                "allocations": [
                    {"amount_cents": allocation.amount_cents, "invoice_id": allocation.invoice_id, "record_id": allocation.record_id}
                    for allocation in allocations
                ],
                "record_ids": record_ids,
            }
        ]
    if disposition == "needs_review" and not allocations:
        groups = []
    return Decision(
        record_ids=record_ids,
        disposition=disposition,
        lifecycle=lifecycle,
        auto_resolved=auto_resolved,
        review_required=review_required,
        groups=groups,
        outstanding_cents=outstanding_cents,
        discrepancy_cents=discrepancy_cents,
        exception_type=exception_type,
        duplicate_record_ids=sorted(duplicate_record_ids or []),
        candidate_record_ids=sorted(candidate_record_ids or []),
        counted_once_cents=counted_once_cents,
        rule_id=rule_id,
        evidence=pack_evidence(records, allocations),
        explanation=explanation,
        investigation=investigation,
        scores=scores or {},
    )


def _full_allocations(records: list[Record], invoice: Record) -> list[Allocation]:
    return [Allocation(record.record_id, invoice.record_id, record.amount_cents) for record in records]


def _allocations_of(decision: Decision) -> list[Allocation]:
    found = []
    for group in decision.groups:
        for item in group["allocations"]:
            found.append(Allocation(item["record_id"], item["invoice_id"], item["amount_cents"]))
    return found


def _explain_match(rule_id: str, records: list[Record]) -> str:
    bits = [
        f"{record.source_type} {record.record_id} {record.amount_cents} cents {record.direction} {record.booked_on.isoformat()} {record.reference}"
        for record in sorted(records, key=lambda item: item.record_id)
    ]
    return f"Rule {rule_id}. " + "; ".join(bits) + "."


def _refs_differ(records: list[Record]) -> bool:
    return len({record.reference for record in records}) > 1


def _investigation(
    kind: str,
    records: list[Record],
    reasons: list[str],
    hypotheses: list[dict[str, Any]],
    detected_discrepancy_cents: int | None = None,
) -> dict[str, Any]:
    return {
        "candidate_record_ids": sorted(record.record_id for record in records),
        "detected_discrepancy_cents": detected_discrepancy_cents,
        "hypotheses": hypotheses,
        "investigation_type": kind,
        "reasons": reasons,
        "record_ids": sorted(record.record_id for record in records),
        "remaining_available_cents": {record.record_id: record.amount_cents for record in records},
    }


def _note_competition(run: _Run, records: list[Record], rule_id: str) -> None:
    ids = sorted({record.record_id for record in records if record is not None})
    if not ids:
        return
    run.held.update(ids)
    run.investigations.append(
        {
            "candidate_record_ids": ids,
            "hypotheses": [],
            "investigation_type": "competing_candidates",
            "reasons": [f"More than one supported {rule_id} candidate. None were auto-resolved."],
            "record_ids": ids,
        }
    )


def _pair_directions(left: Record, right: Record) -> bool:
    sources = {left.source_type: left, right.source_type: right}
    if "invoice" not in sources:
        bank = sources.get("bank_statement")
        ledger = sources.get("ledger")
        if bank is None or ledger is None:
            return False
        return (bank.direction, ledger.direction) in {("debit", "credit"), ("credit", "debit")}
    invoice = sources["invoice"]
    bank_direction, ledger_direction = cash_directions(invoice.direction)
    other = left if right.source_type == "invoice" else right
    if other.source_type == "bank_statement":
        return other.direction == bank_direction
    return other.direction == ledger_direction
