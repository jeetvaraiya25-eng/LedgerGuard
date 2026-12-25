"""File validation that does not need PostgreSQL."""

import json

import pytest

from app.finance.ingest import IngestError, parse_upload
from app.finance.sample import demo_records
from app.matching.pipeline import reconcile


def _csv(amount: str = "50.00", record_id: str = "bank-1", extra: str = "") -> bytes:
    header = "record_id,amount,currency,booked_on,counterparty,reference,description,direction,account_id"
    row = f"{record_id},{amount},USD,2026-03-01,Northwind Supplies,INV-100,Supplier payment,debit,SYN-100"
    return (header + "\n" + row + extra).encode()


def test_decimal_amount_becomes_integer_cents() -> None:
    rows = parse_upload("statement.csv", _csv("12.34"), "bank_statement")
    assert rows[0]["amount_cents"] == 1234
    assert isinstance(rows[0]["amount_cents"], int)


def test_ambiguous_amounts_are_rejected() -> None:
    with pytest.raises(IngestError) as caught:
        parse_upload("statement.csv", _csv("12.345"), "bank_statement")
    assert caught.value.errors[0]["field"] == "amount"
    with pytest.raises(IngestError):
        parse_upload("statement.csv", _csv("12"), "bank_statement")
    payload = {
        "records": [
            {
                "record_id": "bank-1",
                "amount": 12.34,
                "currency": "USD",
                "booked_on": "2026-03-01",
                "counterparty": "Northwind Supplies",
                "reference": "INV-100",
                "description": "Supplier payment",
                "direction": "debit",
                "account_id": "SYN-100",
            }
        ]
    }
    with pytest.raises(IngestError):
        parse_upload("statement.json", json.dumps(payload).encode(), "bank_statement")


def test_duplicate_record_ids_report_a_row_number() -> None:
    content = _csv() + b"\nbank-1,10.00,USD,2026-03-01,Northwind Supplies,INV-100,Supplier payment,debit,SYN-100\n"
    with pytest.raises(IngestError) as caught:
        parse_upload("statement.csv", content, "bank_statement")
    assert caught.value.errors[0]["row"] == 2


def test_path_filename_is_rejected() -> None:
    with pytest.raises(IngestError):
        parse_upload("../statement.csv", _csv(), "bank_statement")


def test_oversized_file_is_rejected() -> None:
    with pytest.raises(IngestError):
        parse_upload("statement.csv", b"x" * 1_000_001, "bank_statement")


def test_financial_routes_require_a_bearer_token() -> None:
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    app = create_app(Settings(_env_file=None, supabase_url="https://example.supabase.co"))
    client = TestClient(app)
    response = client.get("/workspaces/00000000-0000-4000-8000-0000000000aa/datasets")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_demo_dataset_has_one_automatic_match_and_one_review() -> None:
    rows = demo_records()
    outcome = reconcile(
        [row for row in rows if row["source_type"] == "bank_statement"],
        [row for row in rows if row["source_type"] == "ledger"],
        [row for row in rows if row["source_type"] == "invoice"],
    )
    automatic = [item for item in outcome.decisions if item.auto_resolved]
    review = [item for item in outcome.decisions if item.review_required]
    assert len(automatic) == 1
    assert len(review) == 1
    assert "labels" not in rows[0]


@pytest.mark.parametrize("body", [
    b'{"source_type":[],"records":[]}',
    b'[{"amount":{"value":1}}]',
    b'[' * 1500 + b']' * 1500,
    b'[{"description":"\\ud800"}]',
    b'[{"account_id":"\\u0000"}]',
    b'[{}' + b',{}' * 5000 + b']',
])
def test_malformed_upload_is_rejected_cleanly(body):
    with pytest.raises(IngestError):
        parse_upload("bank.json", body, "bank_statement")


@pytest.mark.parametrize("amount", ["١٢.٣٤", "１２.３４", "۱۲.۳۴"])
def test_non_ascii_digits_are_rejected(amount: str) -> None:
    with pytest.raises(IngestError) as caught:
        parse_upload("statement.csv", _csv(amount), "bank_statement")
    assert caught.value.errors[0]["field"] == "amount"


def test_non_ascii_amount_cents_are_rejected() -> None:
    record = {
        "record_id": "bank-1",
        "amount_cents": "١٢٣٤",
        "currency": "USD",
        "booked_on": "2026-03-01",
        "counterparty": "Northwind Supplies",
        "reference": "INV-100",
        "description": "Supplier payment",
        "direction": "debit",
    }
    with pytest.raises(IngestError) as caught:
        parse_upload("statement.json", json.dumps({"records": [record]}).encode(), "bank_statement")
    assert caught.value.errors[0]["field"] == "amount_cents"


def test_amount_above_the_limit_names_the_limit() -> None:
    with pytest.raises(IngestError) as caught:
        parse_upload("statement.csv", _csv("10000000000000.01"), "bank_statement")
    assert "supported maximum" in caught.value.errors[0]["message"]
    rows = parse_upload("statement.csv", _csv("10000000000000.00"), "bank_statement")
    assert rows[0]["amount_cents"] == 10**15
