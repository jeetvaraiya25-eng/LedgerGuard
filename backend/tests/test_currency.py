"""Native currency registry, ingestion, matching, and preference rules."""

import json
from datetime import datetime, timezone
from uuid import UUID

import pytest

from app.currency import DEFAULT_CURRENCY, SUPPORTED_CODES, normalize_currency
from app.database.models import UserProfile, Workspace
from app.finance.ingest import IngestError, parse_upload
from app.finance.sample import demo_records, labeled_records
from app.integrity.engine import authorize_proposal
from app.matching.config import MatchConfig
from app.matching.pipeline import reconcile
from app.matching.validate import raw_row_hash
from tests.test_matching import _payable, _row, _split
from app.schemas.users import UserProfileWrite
from app.schemas.workspaces import WorkspaceCreate
from app.security.access import create_own_workspace, save_own_profile
from tests.test_auth import MemoryStore

CODES = SUPPORTED_CODES


def _csv(currency: str = "USD", amount: str = "50.00") -> bytes:
    header = "record_id,amount,currency,booked_on,counterparty,reference,description,direction,account_id"
    row = f"bank-1,{amount},{currency},2026-03-01,Northwind Supplies,INV-100,Supplier payment,debit,SYN-100"
    return (header + "\n" + row).encode()


def test_registry_contains_the_eight_two_decimal_currencies() -> None:
    assert CODES == ("USD", "INR", "EUR", "GBP", "AED", "SGD", "CAD", "AUD")
    assert MatchConfig().currencies == CODES
    assert normalize_currency(" inr ") == "INR"
    assert normalize_currency("JPY") is None
    assert DEFAULT_CURRENCY == "USD"


@pytest.mark.parametrize("code", CODES)
def test_supported_currency_is_accepted_without_conversion(code: str) -> None:
    rows = parse_upload("statement.csv", _csv(code), "bank_statement", expected_currency=code)
    assert rows[0]["currency"] == code
    assert rows[0]["amount_cents"] == 5000


def test_unsupported_and_mismatched_currencies_are_rejected() -> None:
    with pytest.raises(IngestError) as unsupported:
        parse_upload("statement.csv", _csv("JPY"), "bank_statement")
    assert "not supported" in unsupported.value.errors[0]["message"]
    with pytest.raises(IngestError) as mismatch:
        parse_upload("statement.csv", _csv("USD"), "bank_statement", expected_currency="INR")
    assert "does not match" in mismatch.value.errors[0]["message"]


def test_omitted_currency_inherits_the_workspace_currency() -> None:
    payload = {
        "records": [
            {
                "record_id": "bank-1",
                "amount": "50.00",
                "booked_on": "2026-03-01",
                "counterparty": "Northwind Supplies",
                "reference": "INV-100",
                "description": "Supplier payment",
                "direction": "debit",
                "account_id": "SYN-100",
            }
        ]
    }
    rows = parse_upload("statement.json", json.dumps(payload).encode(), "bank_statement", expected_currency="INR")
    assert rows[0]["currency"] == "INR"
    csv_body = (
        b"record_id,amount,booked_on,counterparty,reference,description,direction,account_id\n"
        b"bank-1,50.00,2026-03-01,Northwind Supplies,INV-100,Supplier payment,debit,SYN-100\n"
    )
    inherited = parse_upload("statement.csv", csv_body, "bank_statement", expected_currency="EUR")
    assert inherited[0]["currency"] == "EUR"


def test_mixed_currency_file_is_rejected() -> None:
    content = (
        b"record_id,amount,currency,booked_on,counterparty,reference,description,direction,account_id\n"
        b"bank-1,50.00,USD,2026-03-01,Northwind Supplies,INV-100,Supplier payment,debit,SYN-100\n"
        b"bank-2,50.00,INR,2026-03-01,Northwind Supplies,INV-101,Supplier payment,debit,SYN-100\n"
    )
    with pytest.raises(IngestError) as caught:
        parse_upload("statement.csv", content, "bank_statement")
    assert any(item["field"] == "currency" for item in caught.value.errors)


def test_invalid_precision_is_rejected_for_inr() -> None:
    with pytest.raises(IngestError) as caught:
        parse_upload("statement.csv", _csv("INR", "12.345"), "bank_statement", expected_currency="INR")
    assert caught.value.errors[0]["field"] == "amount"


@pytest.mark.parametrize("code", CODES)
def test_invariance_demo_outcomes_match_usd(code: str) -> None:
    usd = demo_records("USD")
    other = demo_records(code)
    usd_outcome = reconcile(
        [row for row in usd if row["source_type"] == "bank_statement"],
        [row for row in usd if row["source_type"] == "ledger"],
        [row for row in usd if row["source_type"] == "invoice"],
    )
    other_outcome = reconcile(
        [row for row in other if row["source_type"] == "bank_statement"],
        [row for row in other if row["source_type"] == "ledger"],
        [row for row in other if row["source_type"] == "invoice"],
    )
    assert [item.rule_id for item in other_outcome.decisions] == [item.rule_id for item in usd_outcome.decisions]
    assert [item.auto_resolved for item in other_outcome.decisions] == [item.auto_resolved for item in usd_outcome.decisions]
    assert [item.outstanding_cents for item in other_outcome.decisions] == [item.outstanding_cents for item in usd_outcome.decisions]


def test_cross_currency_rows_are_not_matched() -> None:
    rows = demo_records("USD")
    rows[0]["currency"] = "INR"
    rows[0]["raw_row_hash"] = raw_row_hash(rows[0])
    outcome = reconcile(
        [row for row in rows if row["source_type"] == "bank_statement"],
        [row for row in rows if row["source_type"] == "ledger"],
        [row for row in rows if row["source_type"] == "invoice"],
    )
    automatic = [item for item in outcome.decisions if item.auto_resolved]
    assert automatic == []


def test_preference_and_workspace_currency_are_isolated() -> None:
    store = MemoryStore()
    user_a = UUID("11111111-1111-1111-1111-111111111111")
    user_b = UUID("22222222-2222-2222-2222-222222222222")
    save_own_profile(store, user_a, UserProfileWrite(display_name="Ada", default_currency="INR"))
    save_own_profile(store, user_b, UserProfileWrite(display_name="Bea"))
    assert store.get_profile(user_a).default_currency == "INR"
    assert store.get_profile(user_b).default_currency == "USD"
    india = create_own_workspace(store, user_a, WorkspaceCreate(name="India Operations"))
    europe = create_own_workspace(store, user_a, WorkspaceCreate(name="European Operations", currency="EUR"))
    assert india.currency == "INR"
    assert europe.currency == "EUR"
    save_own_profile(store, user_a, UserProfileWrite(default_currency="EUR"))
    assert store.get_profile(user_a).default_currency == "EUR"
    assert store.get_workspace(user_a, india.id).currency == "INR"
    assert store.get_workspace(user_b, india.id) is None
    with pytest.raises(Exception):
        UserProfileWrite(default_currency="JPY")
    with pytest.raises(Exception):
        WorkspaceCreate(name="Bad", currency="JPY")


def test_profile_defaults_are_usd() -> None:
    now = datetime.now(timezone.utc)
    profile = UserProfile(
        id=UUID("11111111-1111-1111-1111-111111111111"),
        default_currency="USD",
        created_at=now,
        updated_at=now,
    )
    workspace = Workspace(
        id=UUID("22222222-2222-2222-2222-222222222222"),
        owner_id=profile.id,
        name="Books",
        currency="USD",
        created_at=now,
        updated_at=now,
    )
    assert profile.default_currency == "USD"
    assert workspace.currency == "USD"


def test_inr_comprehensive_outcomes_match_the_usd_fixture() -> None:
    """Expected INR outcomes are the same integer results as the USD cases."""
    exact = labeled_records(_payable("b", "l", "i", 125_000_000, "Harbor Pine Supply", "INV-INR"), "INR")
    split = labeled_records(
        [
            _row("sb0", "bank_statement", 75_000_000, "Sable Orchard Goods", "INV-SPLIT", "debit", "2026-02-01"),
            _row("sl0", "ledger", 75_000_000, "Sable Orchard Goods", "INV-SPLIT", "credit", "2026-02-01"),
            _row("sb1", "bank_statement", 50_000_000, "Sable Orchard Goods", "INV-SPLIT", "debit", "2026-02-02"),
            _row("sl1", "ledger", 50_000_000, "Sable Orchard Goods", "INV-SPLIT", "credit", "2026-02-02"),
            _row("si", "invoice", 125_000_000, "Sable Orchard Goods", "INV-SPLIT", "credit", "2026-02-01"),
        ],
        "INR",
    )
    batch = labeled_records(
        [
            _row("bb", "bank_statement", 100_000_000, "Quinlan Field Instruments", "PAY-1", "debit"),
            _row("bl", "ledger", 100_000_000, "Quinlan Field Instruments", "PAY-1", "credit"),
            _row("bi1", "invoice", 60_000_000, "Quinlan Field Instruments", "INV-A", "credit"),
            _row("bi2", "invoice", 40_000_000, "Quinlan Field Instruments", "INV-B", "credit"),
        ],
        "INR",
    )
    partial = labeled_records(
        [
            _row("pb", "bank_statement", 400_000, "Cinder Route Logistics", "INV-P", "debit"),
            _row("pl", "ledger", 400_000, "Cinder Route Logistics", "INV-P", "credit"),
            _row("pi", "invoice", 1_000_000, "Cinder Route Logistics", "INV-P", "credit"),
        ],
        "INR",
    )
    exact_out = reconcile(*_split(exact))
    split_out = reconcile(*_split(split))
    batch_out = reconcile(*_split(batch))
    partial_out = reconcile(*_split(partial))
    assert any(item.rule_id == "exact_trio" and item.auto_resolved for item in exact_out.decisions)
    assert any(item.rule_id == "split_payment" and item.auto_resolved for item in split_out.decisions)
    assert any(item.rule_id == "batched_payment" and item.auto_resolved for item in batch_out.decisions)
    gap = next(item for item in partial_out.decisions if set(item.record_ids) == {"pb", "pl", "pi"})
    assert gap.auto_resolved is False
    assert gap.discrepancy_cents == 600_000
    assert gap.outstanding_cents == 0
    missing = labeled_records(
        [
            _row("ml", "ledger", 250_000, "Westmere Tinware", "INV-M", "credit"),
            _row("mi", "invoice", 250_000, "Westmere Tinware", "INV-M", "credit"),
        ],
        "INR",
    )
    missing_out = reconcile(*_split(missing))
    assert any(item.rule_id == "missing_bank" and item.groups[0]["allocations"] == [] for item in missing_out.decisions)
    duplicate_base = labeled_records(_payable("db", "dl", "di", 500_000, "Brindle Paper Co", "INV-DUP"), "INR")
    copy = dict(duplicate_base[0])
    copy["record_id"] = "db-copy"
    copy["raw_row_hash"] = raw_row_hash(copy)
    duplicate_out = reconcile(*_split(duplicate_base + [copy]))
    duplicate = next(item for item in duplicate_out.decisions if item.rule_id == "duplicate_bank")
    assert duplicate.auto_resolved is False
    ambiguous = labeled_records(
        [
            _row("ab", "bank_statement", 500_000, "Lowell Glassworks", "PAY-3", "debit"),
            _row("al", "ledger", 500_000, "Lowell Glassworks", "PAY-3", "credit"),
            _row("ai1", "invoice", 500_000, "Lowell Glassworks", "INV-4", "credit"),
            _row("ai2", "invoice", 500_000, "Lowell Glassworks", "INV-5", "credit"),
        ],
        "INR",
    )
    ambiguous_out = reconcile(*_split(ambiguous))
    assert any(item.rule_id == "ambiguous" and item.auto_resolved is False for item in ambiguous_out.decisions)
    conflicting = labeled_records(
        [
            _row("cb", "bank_statement", 500_000, "Westmere Tinware", "INV-B", "debit"),
            _row("cl", "ledger", 500_000, "Westmere Tinware", "INV-A", "credit"),
            _row("cia", "invoice", 500_000, "Westmere Tinware", "INV-A", "credit"),
            _row("cib", "invoice", 800_000, "Westmere Tinware", "INV-B", "credit"),
        ],
        "INR",
    )
    conflict_out = reconcile(*_split(conflicting))
    found = next(item for item in conflict_out.decisions if item.rule_id == "conflicting_evidence")
    assert found.auto_resolved is False
    fuzzy = labeled_records(
        [
            _row("fb", "bank_statement", 500_000, "Yarrow Clay", "INV-42", "debit"),
            _row("fl", "ledger", 500_000, "Yarrow Clay Collective", "INV-42", "credit"),
            _row("fi", "invoice", 500_000, "Yarrow Clay Collective", "INV-42", "credit"),
        ],
        "INR",
    )
    fuzzy_out = reconcile(*_split(fuzzy))
    assert any(item.rule_id in {"fuzzy_counterparty", "exact_trio"} and item.auto_resolved for item in fuzzy_out.decisions)


def test_cross_currency_human_approval_is_not_authorized() -> None:
    from app.integrity.engine import review_proposal
    from app.matching.models import Decision

    rows = labeled_records(_payable("b", "l", "i", 5000, "Acme Supply", "INV-1"), "USD")
    foreign = [dict(row) for row in rows]
    foreign[0]["currency"] = "INR"
    foreign[0]["raw_row_hash"] = raw_row_hash(foreign[0])
    decision = Decision(
        record_ids=["b", "l", "i"],
        disposition="needs_review",
        lifecycle="escalated",
        auto_resolved=False,
        review_required=True,
        groups=[],
    )
    proposal = {
        "allocation_record_ids": ["b", "l", "i"],
        "allocation_invoice_ids": ["i", "i", "i"],
        "allocation_amounts": [5000, 5000, 5000],
        "outstanding_cents": 0,
        "discrepancy_cents": 0,
        "next_action": "propose_candidate",
    }
    refused = review_proposal(
        [row for row in foreign if row["source_type"] == "bank_statement"],
        [row for row in foreign if row["source_type"] == "ledger"],
        [row for row in foreign if row["source_type"] == "invoice"],
        decision,
        proposal,
        None,
        require_verifier=False,
        consumed=set(),
    )
    assert refused.eligible is False
    assert "currency" in refused.assessment.failed


def test_sample_downloads_omit_currency_so_upload_can_inherit() -> None:
    from pathlib import Path

    samples = Path(__file__).resolve().parents[1] / "samples"
    for name, source in (
        ("bank_statement.csv", "bank_statement"),
        ("ledger.csv", "ledger"),
        ("invoice.csv", "invoice"),
        ("bank_statement.json", "bank_statement"),
    ):
        rows = parse_upload(name, (samples / name).read_bytes(), source, expected_currency="INR")
        assert {row["currency"] for row in rows} == {"INR"}


def test_cross_currency_model_proposal_is_not_authorized() -> None:
    from app.matching.models import Decision

    rows = labeled_records(_payable("b", "l", "i", 5000, "Acme Supply", "INV-1"), "USD")
    foreign = [dict(row) for row in rows]
    foreign[0]["currency"] = "INR"
    foreign[0]["raw_row_hash"] = raw_row_hash(foreign[0])
    decision = Decision(
        record_ids=["b", "l", "i"],
        disposition="needs_review",
        lifecycle="escalated",
        auto_resolved=False,
        review_required=True,
        groups=[],
    )
    proposal = {
        "allocation_record_ids": ["b", "l", "i"],
        "allocation_invoice_ids": ["i", "i", "i"],
        "allocation_amounts": [5000, 5000, 5000],
        "outstanding_cents": 0,
        "discrepancy_cents": 0,
        "next_action": "propose_candidate",
    }
    refused = authorize_proposal(
        [row for row in foreign if row["source_type"] == "bank_statement"],
        [row for row in foreign if row["source_type"] == "ledger"],
        [row for row in foreign if row["source_type"] == "invoice"],
        decision,
        proposal,
        None,
        require_verifier=False,
        consumed=set(),
    )
    assert refused.authorized == 0
    assert "currency" in refused.verdicts[0].failed_checks


def test_format_minor_reads_like_money() -> None:
    from app.currency import format_minor

    assert format_minor(6000, "INR") == "60.00 INR"
    assert format_minor(5, "EUR") == "0.05 EUR"
    assert format_minor(123456789, "AED") == "1,234,567.89 AED"
    assert format_minor(-150, "USD") == "-1.50 USD"
