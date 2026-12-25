"""Financial reporting amounts. Expected Phase 1 outcomes are loaded from the fixture."""

import csv
import json
from pathlib import Path

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID

from app.finance.amounts import reporting_amounts
from app.finance.datasets import current_completed_runs, unmatched_record_count
from app.finance.ingest import parse_upload
from app.matching import MatchConfig, reconcile
from app.matching.validate import raw_row_hash

ROOT = Path(__file__).resolve().parents[2]
PHASE1 = ROOT / "eval" / "datasets" / "phase1"
EXPECTED = json.loads((PHASE1 / "expected-financial-outcomes.json").read_text(encoding="utf-8"))


def _phase1_sources() -> tuple[list[dict], list[dict], list[dict]]:
    bank = parse_upload("phase1_bank_statement.csv", (PHASE1 / "phase1_bank_statement.csv").read_bytes(), "bank_statement")
    ledger = parse_upload("phase1_ledger.csv", (PHASE1 / "phase1_ledger.csv").read_bytes(), "ledger")
    invoices = parse_upload("phase1_invoice.csv", (PHASE1 / "phase1_invoice.csv").read_bytes(), "invoice")
    return bank, ledger, invoices


def _records(bank, ledger, invoices) -> dict[str, dict]:
    return {row["record_id"]: row for row in [*bank, *ledger, *invoices]}


def _row(record_id: str, source: str, amount: int, party: str, reference: str, direction: str, currency: str = "USD") -> dict:
    body = {
        "account_id": "SYN-00000001" if source == "bank_statement" else None,
        "amount_cents": amount,
        "booked_on": "2026-03-20",
        "counterparty": party,
        "currency": currency,
        "description": "SYNTHETIC reporting case",
        "direction": direction,
        "record_id": record_id,
        "reference": reference,
        "source_type": source,
    }
    body["raw_row_hash"] = raw_row_hash(body)
    return body


def test_phase1_expected_outcomes_were_defined_independently():
    assert EXPECTED["record_count"] == 28
    assert EXPECTED["authorized_automatic_cents"] == 27500
    assert EXPECTED["observed_discrepancy_cents"] == 6000
    names = [case["name"] for case in EXPECTED["cases"]]
    assert names == [
        "exact",
        "fuzzy_counterparty",
        "split_payment",
        "batched_payment",
        "duplicate_bank",
        "missing_bank",
        "amount_gap",
        "ambiguous",
    ]


def test_phase1_matcher_reports_the_expected_financial_amounts():
    bank, ledger, invoices = _phase1_sources()
    assert len(bank) + len(ledger) + len(invoices) == 28
    outcome = reconcile(bank, ledger, invoices)
    records = _records(bank, ledger, invoices)
    by_ids = {tuple(sorted(decision.record_ids)): decision for decision in outcome.decisions}
    authorized = 0
    discrepancy = 0
    exposure = 0
    for case in EXPECTED["cases"]:
        decision = by_ids[tuple(sorted(case["record_ids"]))]
        reported = reporting_amounts(decision, records)
        assert decision.rule_id == case["rule_id"], case["name"]
        assert decision.auto_resolved is case["auto_resolved"], case["name"]
        assert decision.outstanding_cents == case["outstanding_cents"], case["name"]
        assert decision.discrepancy_cents == case["discrepancy_cents"], case["name"]
        assert reported["outstanding_known"] is case["outstanding_known"], case["name"]
        assert reported["unresolved_exposure_cents"] == case["unresolved_exposure_cents"], case["name"]
        if case["auto_resolved"]:
            authorized += reported["authorized_allocation_cents"]
            assert reported["authorized_allocation_cents"] == case["authorized_allocation_cents"]
        else:
            assert reported["authorized_allocation_cents"] == 0
            assert decision.auto_resolved is False
        if "observed_shortfall_cents" in case:
            assert reported["observed_shortfall_cents"] == case["observed_shortfall_cents"], case["name"]
        if "missing_evidence_cents" in case:
            assert reported["missing_evidence_cents"] == case["missing_evidence_cents"]
            assert decision.discrepancy_cents == 0
        if "counted_once_cents" in case:
            assert decision.counted_once_cents == case["counted_once_cents"]
        discrepancy += decision.discrepancy_cents
        if reported["unresolved_exposure_known"]:
            exposure += reported["unresolved_exposure_cents"] or 0
    assert authorized == EXPECTED["authorized_automatic_cents"]
    assert discrepancy == EXPECTED["observed_discrepancy_cents"]
    assert exposure == EXPECTED["unresolved_exposure_cents"]
    gap = by_ids[tuple(sorted(EXPECTED["cases"][6]["record_ids"]))]
    assert gap.outstanding_cents + gap.discrepancy_cents == 6000
    assert gap.auto_resolved is False


def test_short_payment_overpayment_partial_text_and_missing_sources():
    short = [
        _row("b", "bank_statement", 4000, "Gap Vendor", "INV-SHORT", "debit"),
        _row("l", "ledger", 4000, "Gap Vendor", "INV-SHORT", "credit"),
        _row("i", "invoice", 10000, "Gap Vendor", "INV-SHORT", "credit"),
    ]
    short[2]["description"] = "Partial payment toward the open invoice."
    short[2]["raw_row_hash"] = raw_row_hash(short[2])
    outcome = reconcile(*_split(short))
    decision = next(item for item in outcome.decisions if item.rule_id == "partial_or_amount_discrepancy")
    assert decision.discrepancy_cents == 6000
    assert decision.outstanding_cents == 0
    assert decision.auto_resolved is False

    over = [
        _row("b", "bank_statement", 12000, "Over Vendor", "INV-OVER", "debit"),
        _row("l", "ledger", 12000, "Over Vendor", "INV-OVER", "credit"),
        _row("i", "invoice", 10000, "Over Vendor", "INV-OVER", "credit"),
    ]
    over_decision = next(item for item in reconcile(*_split(over)).decisions if item.rule_id == "amount_overpayment")
    assert over_decision.discrepancy_cents == 2000
    assert over_decision.auto_resolved is False
    assert over_decision.groups == []

    missing_ledger = reconcile(
        [_row("b", "bank_statement", 1800, "Missing Ledger Co", "INV-ML", "debit")],
        [],
        [_row("i", "invoice", 1800, "Missing Ledger Co", "INV-ML", "credit")],
    )
    ledger_case = next(item for item in missing_ledger.decisions if item.rule_id == "missing_ledger")
    reported = reporting_amounts(ledger_case, _records(
        [_row("b", "bank_statement", 1800, "Missing Ledger Co", "INV-ML", "debit")],
        [],
        [_row("i", "invoice", 1800, "Missing Ledger Co", "INV-ML", "credit")],
    ))
    assert ledger_case.discrepancy_cents == 0
    assert reported["missing_evidence_cents"] == 1800

    missing_invoice = reconcile(
        [_row("b", "bank_statement", 1900, "Missing Invoice Co", "INV-MI", "debit")],
        [_row("l", "ledger", 1900, "Missing Invoice Co", "INV-MI", "credit")],
        [],
    )
    invoice_case = next(item for item in missing_invoice.decisions if item.rule_id == "missing_invoice")
    assert invoice_case.rule_id == "missing_invoice"
    assert invoice_case.discrepancy_cents == 0


def test_duplicates_ambiguous_candidates_and_currency_separation():
    original = [
        _row("b1", "bank_statement", 3300, "Duplicate Mill", "INV-DUP", "debit"),
        _row("l1", "ledger", 3300, "Duplicate Mill", "INV-DUP", "credit"),
        _row("i1", "invoice", 3300, "Duplicate Mill", "INV-DUP", "credit"),
    ]
    copy = dict(original[0])
    copy["record_id"] = "b1-copy"
    copy["raw_row_hash"] = raw_row_hash(copy)
    duplicate = next(item for item in reconcile(*_split(original + [copy])).decisions if item.rule_id == "duplicate_bank")
    reported = reporting_amounts(duplicate, _records(original + [copy], [], []))
    assert duplicate.counted_once_cents == 3300
    assert reported["unresolved_exposure_cents"] == 3300

    ambiguous = [
        _row("b", "bank_statement", 3000, "Ambiguous Parts", "PAY-AMB", "debit"),
        _row("l", "ledger", 3000, "Ambiguous Parts", "PAY-AMB", "credit"),
        _row("i1", "invoice", 3000, "Ambiguous Parts", "INV-A", "credit"),
        _row("i2", "invoice", 3000, "Ambiguous Parts", "INV-B", "credit"),
    ]
    review = next(item for item in reconcile(*_split(ambiguous)).decisions if item.rule_id == "ambiguous")
    amounts = reporting_amounts(review, _records(ambiguous, [], []))
    assert amounts["unresolved_exposure_cents"] == 3000
    assert amounts["unresolved_exposure_cents"] != 6000

    usd = [
        _row("bu", "bank_statement", 5000, "Usd Co", "INV-USD", "debit", "USD"),
        _row("lu", "ledger", 5000, "Usd Co", "INV-USD", "credit", "USD"),
        _row("iu", "invoice", 5000, "Usd Co", "INV-USD", "credit", "USD"),
    ]
    eur = [
        _row("be", "bank_statement", 7000, "Eur Co", "INV-EUR", "debit", "EUR"),
        _row("le", "ledger", 7000, "Eur Co", "INV-EUR", "credit", "EUR"),
        _row("ie", "invoice", 10000, "Eur Co", "INV-EUR", "credit", "EUR"),
    ]
    outcome = reconcile(*_split(usd + eur), config=MatchConfig(currencies=("USD", "EUR")))
    usd_match = next(item for item in outcome.decisions if "bu" in item.record_ids)
    eur_gap = next(item for item in outcome.decisions if "be" in item.record_ids)
    assert usd_match.auto_resolved is True
    assert eur_gap.rule_id == "partial_or_amount_discrepancy"
    assert eur_gap.discrepancy_cents == 3000
    assert reporting_amounts(eur_gap, _records(usd + eur, [], []))["currency"] == "EUR"


def _split(rows: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    return (
        [row for row in rows if row["source_type"] == "bank_statement"],
        [row for row in rows if row["source_type"] == "ledger"],
        [row for row in rows if row["source_type"] == "invoice"],
    )


def test_historical_stored_discrepancy_stays_distinct_from_observed_shortfall():
    bank, ledger, invoices = _phase1_sources()
    records = _records(bank, ledger, invoices)
    gap_ids = EXPECTED["cases"][6]["record_ids"]
    historical = SimpleNamespace(
        record_ids=gap_ids,
        auto_resolved=False,
        human_authorized=False,
        outstanding_cents=0,
        discrepancy_cents=0,
        rule_id="partial_or_amount_discrepancy",
        exception_type=None,
        duplicate_record_ids=[],
        groups=[],
    )
    reported = reporting_amounts(historical, records)
    assert reported["discrepancy_cents"] == 0
    assert reported["observed_shortfall_cents"] == 6000
    assert reported["outstanding_cents"] == 0
    assert reported["outstanding_known"] is False
    assert reported["unresolved_exposure_cents"] == 10000


def test_current_run_selection_and_dataset_scoped_unmatched():
    dataset_a = UUID("00000000-0000-4000-8000-0000000000a1")
    dataset_b = UUID("00000000-0000-4000-8000-0000000000b2")
    first = SimpleNamespace(
        id=UUID("00000000-0000-4000-8000-000000000011"),
        dataset_id=dataset_a,
        status="COMPLETED_WITH_REVIEW",
        completed_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        created_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    failed = SimpleNamespace(
        id=UUID("00000000-0000-4000-8000-000000000012"),
        dataset_id=dataset_a,
        status="FAILED",
        completed_at=datetime(2026, 3, 2, tzinfo=timezone.utc),
        created_at=datetime(2026, 3, 2, tzinfo=timezone.utc),
    )
    cancelled = SimpleNamespace(
        id=UUID("00000000-0000-4000-8000-000000000013"),
        dataset_id=dataset_a,
        status="CANCELLED",
        completed_at=datetime(2026, 3, 3, tzinfo=timezone.utc),
        created_at=datetime(2026, 3, 3, tzinfo=timezone.utc),
    )
    later = SimpleNamespace(
        id=UUID("00000000-0000-4000-8000-000000000014"),
        dataset_id=dataset_a,
        status="COMPLETED",
        completed_at=datetime(2026, 3, 4, tzinfo=timezone.utc),
        created_at=datetime(2026, 3, 4, tzinfo=timezone.utc),
    )
    other = SimpleNamespace(
        id=UUID("00000000-0000-4000-8000-000000000015"),
        dataset_id=dataset_b,
        status="COMPLETED_WITH_REVIEW",
        completed_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        created_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    current = current_completed_runs([first, failed, cancelled, later, other])
    assert current[dataset_a] is later
    assert current[dataset_b] is other
    source_ids = {(dataset_a, "shared-bank"), (dataset_b, "shared-bank"), (dataset_a, "open-row")}
    allocated = {(dataset_a, "shared-bank")}
    assert unmatched_record_count(source_ids, allocated) == 2


def test_phase1_csv_rows_are_synthetic():
    for name in ("phase1_bank_statement.csv", "phase1_ledger.csv", "phase1_invoice.csv"):
        with (PHASE1 / name).open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert rows
        assert all(row["description"].startswith("SYNTHETIC") for row in rows)
