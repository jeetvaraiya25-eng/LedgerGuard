"""Hand-built matcher cases. These do not use generator labels or the harness."""

import ast
import time
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.matching import MatchConfig, MatchInputError, reconcile
from app.matching.books import Books
from app.matching.normalize import normalize_counterparty, normalize_reference
from app.matching.validate import load_records, raw_row_hash

ROOT = Path(__file__).resolve().parents[2]


def _row(
    record_id: str,
    source: str,
    amount: int,
    party: str,
    reference: str,
    direction: str,
    booked: str = "2026-02-01",
    description: str = "Synthetic office supply settlement.",
    currency: str = "USD",
    account: str | None = "SYN-00000001",
) -> dict:
    body = {
        "account_id": account if source == "bank_statement" else None,
        "amount_cents": amount,
        "booked_on": booked,
        "counterparty": party,
        "currency": currency,
        "description": description,
        "direction": direction,
        "record_id": record_id,
        "reference": reference,
        "source_type": source,
    }
    body["raw_row_hash"] = raw_row_hash(body)
    return body


def _payable(bank_id: str, ledger_id: str, invoice_id: str, amount: int, party: str, reference: str, booked: str = "2026-02-01"):
    return [
        _row(bank_id, "bank_statement", amount, party, reference, "debit", booked),
        _row(ledger_id, "ledger", amount, party, reference, "credit", booked),
        _row(invoice_id, "invoice", amount, party, reference, "credit", booked),
    ]


def _split(rows):
    bank, ledger, invoices = [], [], []
    for row in rows:
        {"bank_statement": bank, "ledger": ledger, "invoice": invoices}[row["source_type"]].append(row)
    return bank, ledger, invoices


def _by_rule(outcome):
    return {decision.rule_id: decision for decision in outcome.decisions}


def _signature(outcome):
    found = []
    for decision in outcome.decisions:
        found.append(
            (
                tuple(decision.record_ids),
                decision.rule_id,
                decision.disposition,
                decision.auto_resolved,
                decision.exception_type,
                tuple(
                    (item["record_id"], item["invoice_id"], item["amount_cents"])
                    for group in decision.groups
                    for item in group["allocations"]
                ),
            )
        )
    return tuple(sorted(found))


def test_exact_payable_and_receivable_trios():
    rows = _payable("b1", "l1", "i1", 10000, "Harbor Pine Supply", "INV-10001")
    rows.extend(
        [
            _row("b2", "bank_statement", 8000, "Cinder Route Logistics", "INV-10002", "credit", "2026-02-02"),
            _row("l2", "ledger", 8000, "Cinder Route Logistics", "INV-10002", "debit", "2026-02-02"),
            _row("i2", "invoice", 8000, "Cinder Route Logistics", "INV-10002", "debit", "2026-02-02"),
        ]
    )
    outcome = reconcile(*_split(rows))
    rules = _by_rule(outcome)
    assert rules["exact_trio"].auto_resolved is True
    assert {decision.rule_id for decision in outcome.decisions if decision.auto_resolved} == {"exact_trio"}
    assert sum(decision.auto_resolved for decision in outcome.decisions) == 2
    paid = [item for decision in outcome.decisions if decision.auto_resolved for group in decision.groups for item in group["allocations"]]
    assert {item["amount_cents"] for item in paid} == {10000, 8000}


def test_normalized_reference_and_counterparty_whitespace():
    rows = [
        _row("b", "bank_statement", 5000, "Acme Supply", "INV10001", "debit"),
        _row("l", "ledger", 5000, "  acme   supply ", "INV 10001", "credit"),
        _row("i", "invoice", 5000, "ACME SUPPLY", "INV-10001", "credit"),
    ]
    outcome = reconcile(*_split(rows))
    decision = next(item for item in outcome.decisions if item.auto_resolved)
    assert decision.rule_id == "normalized_reference"
    assert decision.record_ids == ["b", "i", "l"]


def test_suffix_collision_needs_a_shared_reference():
    assert normalize_counterparty("Brindle Paper Co") == normalize_counterparty("Brindle Paper Company")
    same_ref = [
        _row("b", "bank_statement", 5000, "Brindle Paper Co", "INV-9", "debit"),
        _row("l", "ledger", 5000, "Brindle Paper Company", "INV-9", "credit"),
        _row("i", "invoice", 5000, "Brindle Paper Company", "INV-9", "credit"),
    ]
    matched = reconcile(*_split(same_ref))
    assert any(decision.auto_resolved and decision.record_ids == ["b", "i", "l"] for decision in matched.decisions)
    different = [
        _row("b", "bank_statement", 5000, "Brindle Paper Co", "INV-1", "debit"),
        _row("l", "ledger", 5000, "Brindle Paper Company", "INV-2", "credit"),
        _row("i", "invoice", 5000, "Brindle Paper Company", "INV-2", "credit"),
    ]
    separate = reconcile(*_split(different))
    assert all("b" not in decision.record_ids or not decision.auto_resolved for decision in separate.decisions)


def test_fuzzy_counterparty_requires_the_same_reference():
    rows = [
        _row("b", "bank_statement", 7000, "Yarrow Clay", "INV-42", "debit"),
        _row("l", "ledger", 7000, "Yarrow Clay Collective", "INV-42", "credit"),
        _row("i", "invoice", 7000, "Yarrow Clay Collective", "INV-42", "credit"),
        *_payable("b2", "l2", "i2", 7000, "Yarrow Clay Partners", "INV-99"),
    ]
    outcome = reconcile(*_split(rows))
    fuzzy = next(decision for decision in outcome.decisions if decision.rule_id == "fuzzy_counterparty")
    assert fuzzy.auto_resolved is True
    assert fuzzy.record_ids == ["b", "i", "l"]
    assert fuzzy.scores["bank_token_set_ratio"] >= 88
    other = next(decision for decision in outcome.decisions if "b2" in decision.record_ids)
    assert other.auto_resolved is True
    assert "b" not in other.record_ids


def test_low_similarity_names_are_not_auto_matched():
    rows = [
        _row("b", "bank_statement", 7000, "Completely Different Works", "INV-42", "debit"),
        _row("l", "ledger", 7000, "Yarrow Clay Collective", "INV-42", "credit"),
        _row("i", "invoice", 7000, "Yarrow Clay Collective", "INV-42", "credit"),
    ]
    outcome = reconcile(*_split(rows))
    assert all(not decision.auto_resolved for decision in outcome.decisions)


def test_date_window_boundaries():
    def dated(days: int):
        booked = "2026-02-01"
        bank_day = (date.fromisoformat(booked) + timedelta(days=days)).isoformat()
        return [
            _row("b", "bank_statement", 4000, "Harbor Pine Supply", "INV-7", "debit", bank_day),
            _row("l", "ledger", 4000, "Harbor Pine Supply", "INV-7", "credit", booked),
            _row("i", "invoice", 4000, "Harbor Pine Supply", "INV-7", "credit", booked),
        ]

    inside = reconcile(*_split(dated(4)))
    assert any(decision.rule_id == "small_date" and decision.auto_resolved for decision in inside.decisions)
    edge = reconcile(*_split(dated(5)))
    gap = next(decision for decision in edge.decisions if "i" in decision.record_ids and "b" in decision.record_ids)
    assert gap.rule_id == "date_discrepancy"
    assert gap.auto_resolved is False
    assert gap.groups[0]["allocations"] == []
    wide = reconcile(*_split(dated(41)))
    assert all(decision.rule_id != "date_discrepancy" for decision in wide.decisions)
    assert all(not decision.auto_resolved for decision in wide.decisions)


def test_currency_and_direction_are_hard_constraints():
    config = MatchConfig(currencies=("USD", "EUR"))
    rows = _payable("b", "l", "i", 5000, "Harbor Pine Supply", "INV-1")
    rows.append(_row("b-eur", "bank_statement", 5000, "Harbor Pine Supply", "INV-1", "debit", currency="EUR"))
    outcome = reconcile(*_split(rows), config)
    matched = next(decision for decision in outcome.decisions if decision.auto_resolved)
    assert "b-eur" not in matched.record_ids
    flipped = [
        _row("b", "bank_statement", 5000, "Harbor Pine Supply", "INV-1", "credit"),
        _row("l", "ledger", 5000, "Harbor Pine Supply", "INV-1", "credit"),
        _row("i", "invoice", 5000, "Harbor Pine Supply", "INV-1", "credit"),
    ]
    refused = reconcile(*_split(flipped))
    assert all(not decision.auto_resolved for decision in refused.decisions)


def test_split_batch_and_multiple_ledgers():
    split_rows = []
    for index, amount in enumerate((60000, 40000)):
        day = f"2026-02-0{1 + index}"
        split_rows.append(_row(f"sb{index}", "bank_statement", amount, "Sable Orchard Goods", "INV-SPLIT", "debit", day))
        split_rows.append(_row(f"sl{index}", "ledger", amount, "Sable Orchard Goods", "INV-SPLIT", "credit", day))
    split_rows.append(_row("si", "invoice", 100000, "Sable Orchard Goods", "INV-SPLIT", "credit", "2026-02-01"))
    split = reconcile(*_split(split_rows))
    assert any(decision.rule_id == "split_payment" and decision.auto_resolved for decision in split.decisions)
    allocated = sum(item["amount_cents"] for decision in split.decisions for group in decision.groups for item in group["allocations"] if item["record_id"] == "si")
    assert allocated == 100000

    batch_rows = [
        _row("bb", "bank_statement", 100000, "Quinlan Field Instruments", "PAY-1", "debit"),
        _row("bl", "ledger", 100000, "Quinlan Field Instruments", "PAY-1", "credit"),
        _row("bi1", "invoice", 60000, "Quinlan Field Instruments", "INV-A", "credit"),
        _row("bi2", "invoice", 40000, "Quinlan Field Instruments", "INV-B", "credit"),
    ]
    batch = reconcile(*_split(batch_rows))
    batched = next(decision for decision in batch.decisions if decision.rule_id == "batched_payment")
    bank_paid = sum(item["amount_cents"] for group in batched.groups for item in group["allocations"] if item["record_id"] == "bb")
    assert bank_paid == 100000
    assert batched.auto_resolved is True

    multi_rows = [
        _row("mb", "bank_statement", 100000, "Lowell Glassworks", "INV-M", "debit"),
        _row("ml1", "ledger", 50000, "Lowell Glassworks", "INV-M", "credit"),
        _row("ml2", "ledger", 30000, "Lowell Glassworks", "INV-M", "credit"),
        _row("ml3", "ledger", 20000, "Lowell Glassworks", "INV-M", "credit"),
        _row("mi", "invoice", 100000, "Lowell Glassworks", "INV-M", "credit"),
    ]
    multi = reconcile(*_split(multi_rows))
    assert any(decision.rule_id == "multiple_ledger_entries" and decision.auto_resolved for decision in multi.decisions)


def test_two_split_subsets_are_not_auto_resolved():
    rows = [
        _row("b1", "bank_statement", 60000, "Sable Orchard Goods", "INV-SPLIT", "debit"),
        _row("b2", "bank_statement", 40000, "Sable Orchard Goods", "INV-SPLIT", "debit"),
        _row("b3", "bank_statement", 70000, "Sable Orchard Goods", "INV-SPLIT", "debit"),
        _row("b4", "bank_statement", 30000, "Sable Orchard Goods", "INV-SPLIT", "debit"),
        _row("l1", "ledger", 60000, "Sable Orchard Goods", "INV-SPLIT", "credit"),
        _row("l2", "ledger", 40000, "Sable Orchard Goods", "INV-SPLIT", "credit"),
        _row("l3", "ledger", 70000, "Sable Orchard Goods", "INV-SPLIT", "credit"),
        _row("l4", "ledger", 30000, "Sable Orchard Goods", "INV-SPLIT", "credit"),
        _row("i", "invoice", 100000, "Sable Orchard Goods", "INV-SPLIT", "credit"),
    ]
    outcome = reconcile(*_split(rows))
    assert all(not decision.auto_resolved for decision in outcome.decisions)
    assert any(item["investigation_type"] == "competing_candidates" for item in outcome.investigations)


def test_partial_and_amount_gap_stay_unresolved():
    partial = [
        _row("b", "bank_statement", 40000, "Cinder Route Logistics", "INV-P", "debit"),
        _row("l", "ledger", 40000, "Cinder Route Logistics", "INV-P", "credit"),
        _row("i", "invoice", 100000, "Cinder Route Logistics", "INV-P", "credit"),
    ]
    outcome = reconcile(*_split(partial))
    decision = next(item for item in outcome.decisions if set(item.record_ids) == {"b", "l", "i"})
    assert decision.rule_id == "partial_or_amount_discrepancy"
    assert decision.auto_resolved is False
    assert decision.groups == []
    assert decision.investigation["investigation_type"] == "partial_or_amount_discrepancy"
    assert {item["rule_id"] for item in decision.investigation["hypotheses"]} == {"partial_payment", "amount_discrepancy"}
    assert decision.discrepancy_cents == 60000
    assert decision.outstanding_cents == 0
    assert decision.investigation["detected_discrepancy_cents"] == 60000
    assert all(group["allocations"] == [] for decision in outcome.decisions for group in decision.groups)


def test_duplicates_are_not_both_allocated_and_repeats_still_match():
    original = _payable("b1", "l1", "i1", 5000, "Brindle Paper Co", "INV-6")
    copy = dict(original[0])
    copy["record_id"] = "b1-copy"
    copy["raw_row_hash"] = raw_row_hash(copy)
    repeated = _payable("b2", "l2", "i2", 5000, "Brindle Paper Co", "INV-7", "2026-02-08")
    outcome = reconcile(*_split(original + [copy] + repeated))
    duplicate = next(decision for decision in outcome.decisions if decision.rule_id == "duplicate_bank")
    allocated = {item["record_id"] for group in duplicate.groups for item in group["allocations"]}
    assert duplicate.duplicate_record_ids == ["b1", "b1-copy"]
    assert allocated == {"l1", "i1"}
    assert duplicate.counted_once_cents == 5000
    assert duplicate.auto_resolved is False
    repeat = next(decision for decision in outcome.decisions if "b2" in decision.record_ids)
    assert repeat.auto_resolved is True


def test_missing_ambiguous_and_conflicting_shapes():
    missing = [
        _row("l", "ledger", 2500, "Westmere Tinware", "INV-M", "credit"),
        _row("i", "invoice", 2500, "Westmere Tinware", "INV-M", "credit"),
    ]
    missing_outcome = reconcile(*_split(missing))
    assert any(decision.rule_id == "missing_bank" and decision.groups[0]["allocations"] == [] for decision in missing_outcome.decisions)

    ambiguous = [
        _row("b", "bank_statement", 5000, "Lowell Glassworks", "PAY-3", "debit"),
        _row("l", "ledger", 5000, "Lowell Glassworks", "PAY-3", "credit"),
        _row("i1", "invoice", 5000, "Lowell Glassworks", "INV-4", "credit"),
        _row("i2", "invoice", 5000, "Lowell Glassworks", "INV-5", "credit"),
    ]
    ambiguous_outcome = reconcile(*_split(ambiguous))
    review = next(decision for decision in ambiguous_outcome.decisions if decision.rule_id == "ambiguous")
    assert review.exception_type == "ambiguous"
    assert review.groups == []
    assert review.candidate_record_ids == ["b", "i1", "i2", "l"]
    assert review.auto_resolved is False

    conflicting = [
        _row("b", "bank_statement", 5000, "Westmere Tinware", "INV-B", "debit"),
        _row("l", "ledger", 5000, "Westmere Tinware", "INV-A", "credit"),
        _row("ia", "invoice", 5000, "Westmere Tinware", "INV-A", "credit"),
        _row("ib", "invoice", 8000, "Westmere Tinware", "INV-B", "credit"),
    ]
    conflict = reconcile(*_split(conflicting))
    found = next(decision for decision in conflict.decisions if decision.rule_id == "conflicting_evidence")
    assert found.discrepancy_cents == 3000
    assert found.groups == []
    assert found.auto_resolved is False


def test_shared_records_are_not_given_to_the_first_invoice():
    rows = [
        _row("b", "bank_statement", 5000, "Harbor Pine Supply", "INV-1", "debit"),
        _row("l", "ledger", 5000, "Harbor Pine Supply", "INV-1", "credit"),
        _row("i1", "invoice", 5000, "Harbor Pine Supply", "INV-1", "credit"),
        _row("i2", "invoice", 5000, "Harbor Pine Supply", "INV-1", "credit"),
    ]
    outcome = reconcile(*_split(rows))
    assert all(not decision.auto_resolved for decision in outcome.decisions)


def test_books_reject_a_second_allocation_without_changing_state():
    rows = _payable("b", "l", "i", 5000, "Harbor Pine Supply", "INV-1")
    records = load_records(*_split(rows), MatchConfig())
    books = Books(records)
    from app.matching.models import Allocation

    allocations = [Allocation(record.record_id, "i", record.amount_cents) for record in records]
    assert books.commit([record.record_id for record in records], allocations) is True
    shot = books.snapshot()
    assert books.commit([record.record_id for record in records], allocations) is False
    assert books.snapshot() == shot
    books.restore(({"b": 5000, "l": 5000, "i": 5000}, set()))
    assert books.available["b"] == 5000
    assert books.used == set()


def test_search_limits_do_not_auto_settle():
    rows = []
    for index, amount in enumerate((1000, 2000, 3000)):
        rows.append(_row(f"b{index}", "bank_statement", amount, "Sable Orchard Goods", "INV-S", "debit"))
        rows.append(_row(f"l{index}", "ledger", amount, "Sable Orchard Goods", "INV-S", "credit"))
    rows.append(_row("i", "invoice", 6000, "Sable Orchard Goods", "INV-S", "credit"))
    limited = reconcile(*_split(rows), MatchConfig(max_subset_candidates=2))
    assert limited.stats["search_limit_unresolved"] >= 1
    assert all(not decision.auto_resolved for decision in limited.decisions)
    budget = reconcile(*_split(rows), MatchConfig(max_subset_checks=0))
    assert budget.stats["search_budget_exhausted"] >= 1
    assert all(not decision.auto_resolved for decision in budget.decisions)


def test_results_do_not_depend_on_input_order():
    rows = _payable("b", "l", "i", 9000, "Harbor Pine Supply", "INV-1")
    rows.extend(_payable("b2", "l2", "i2", 11000, "Cinder Route Logistics", "INV-2", "2026-03-01"))
    bank, ledger, invoices = _split(rows)
    forward = reconcile(bank, ledger, invoices)
    backward = reconcile(list(reversed(bank)), list(reversed(ledger)), list(reversed(invoices)))
    assert _signature(forward) == _signature(backward)


def test_malformed_records_raise_structured_errors():
    row = _payable("b", "l", "i", 1000, "Harbor Pine Supply", "INV-1")[0]
    row["amount_cents"] = 10.5
    row["raw_row_hash"] = "0" * 64
    with pytest.raises(MatchInputError) as caught:
        reconcile([row, row], [], [])
    fields = {item["field"] for item in caught.value.errors}
    assert "amount_cents" in fields
    assert "record_id" in fields
    broken_date = _payable("b", "l", "i", 1000, "Harbor Pine Supply", "INV-1")
    broken_date[0]["booked_on"] = "02/01/2026"
    broken_date[0]["direction"] = "out"
    with pytest.raises(MatchInputError) as caught:
        reconcile(*_split(broken_date))
    fields = {item["field"] for item in caught.value.errors}
    assert {"booked_on", "direction", "raw_row_hash"} <= fields


def test_evidence_uses_source_values_and_original_amounts_stay_put():
    rows = _payable("b", "l", "i", 4321, "Harbor Pine Supply", "INV-1")
    outcome = reconcile(*_split(rows))
    decision = next(item for item in outcome.decisions if item.auto_resolved)
    amounts = [entry["value"] for entry in decision.evidence if entry.get("field") == "amount_cents"]
    assert amounts == [4321, 4321, 4321]
    assert any(entry.get("kind") == "allocation" for entry in decision.evidence)
    assert normalize_reference("INV-1") == "INV1"
    assert rows[0]["amount_cents"] == 4321


def test_package_does_not_import_the_evaluation_tree():
    package = ROOT / "backend" / "app" / "matching"
    for path in package.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert all(not name.startswith("eval") for name in names)


def test_large_exact_population_stays_deterministic():
    rows = []
    for index in range(800):
        rows.extend(_payable(f"b{index}", f"l{index}", f"i{index}", 1000 + index, f"Party {index}", f"INV-{index}"))
    started = time.perf_counter()
    outcome = reconcile(*_split(rows))
    elapsed = time.perf_counter() - started
    assert outcome.stats["records"] == 2400
    assert outcome.stats["auto_resolved"] == 800
    assert elapsed < 15
