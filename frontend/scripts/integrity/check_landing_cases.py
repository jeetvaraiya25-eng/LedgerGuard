"""Reproduce the landing page's integrity cases with the real gate.

Runs backend/app/integrity on the synthetic v1 rows and checks that each case shown in
lib/landing/integrity.ts gets the verdict and failure code the page states. It reads the
backend and the dataset; it writes nothing and calls no model.

    cd backend && .venv/bin/python ../frontend/scripts/integrity/check_landing_cases.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from app.integrity import gate_deterministic, review_proposal  # noqa: E402
from app.matching.pipeline import reconcile  # noqa: E402

# Case id: (verdict, failure code). lib/landing/integrity.test.ts checks this table against the page.
EXPECTED = {
    "rule": ("PASS", None),
    "proposal": ("FAIL", "unbalanced_sources"),
    "twice": ("CONFLICTING_EVIDENCE", "blocked_record"),
    "ambiguous": ("INSUFFICIENT_EVIDENCE", "reference_or_party"),
}


def main() -> None:
    inputs = ROOT / "eval" / "datasets" / "v1" / "inputs"
    bank, ledger, invoices = (json.loads((inputs / f"{name}.json").read_text())["records"] for name in ("bank", "ledger", "invoices"))
    rows = bank + ledger + invoices
    outcome = reconcile(bank, ledger, invoices)

    def ids(reference: str) -> dict[str, str]:
        return {row["source_type"]: row["record_id"] for row in rows if row["reference"] == reference}

    def decision_for(record_id: str):
        return next(d for d in outcome.decisions if record_id in d.record_ids)

    def proposal(bank_id: str, ledger_id: str, invoice_id: str, amounts: list[int]) -> dict:
        return {"allocation_record_ids": [bank_id, ledger_id, invoice_id], "allocation_invoice_ids": [invoice_id] * 3, "allocation_amounts": amounts}

    found: dict[str, tuple[str, str | None]] = {}

    # The rule settlement: the matcher's exact trio, re-checked by the gate with every other decision.
    trio = ids("INV-95724")
    gate = gate_deterministic(bank, ledger, invoices, outcome.decisions)
    verdict = next(v for v in gate.verdicts if trio["invoice"] in v.record_ids)
    assert set(trio.values()) <= gate.committed_ids, "the exact trio is authorized"
    found["rule"] = (verdict.verdict, verdict.failed_checks[0] if verdict.failed_checks else None)

    # An AI proposal to settle INV-64208 in full from $233.00 of cash, with a SUPPORTED verifier.
    short = ids("INV-64208")
    review = review_proposal(
        bank, ledger, invoices, decision_for(short["invoice"]),
        proposal(short["bank_statement"], short["ledger"], short["invoice"], [23_300, 23_300, 201_400]),
        "SUPPORTED", require_verifier=True, consumed=set(),
    )
    found["proposal"] = (review.assessment.verdict, review.assessment.failed[0])

    # The same INV-95724 rows proposed again after the rule settlement consumed them.
    again = review_proposal(
        bank, ledger, invoices, decision_for(trio["invoice"]),
        proposal(trio["bank_statement"], trio["ledger"], trio["invoice"], [6_800] * 3),
        "SUPPORTED", require_verifier=True, consumed=set(gate.committed_ids),
    )
    found["twice"] = (again.assessment.verdict, again.assessment.failed[0])

    # A pick between two equal invoices whose reference the payment does not carry.
    pay, pick = ids("PAY-68179"), ids("INV-78070")
    ambiguous = review_proposal(
        bank, ledger, invoices, decision_for(pay["bank_statement"]),
        proposal(pay["bank_statement"], pay["ledger"], pick["invoice"], [287_200] * 3),
        "SUPPORTED", require_verifier=True, consumed=set(),
    )
    found["ambiguous"] = (ambiguous.assessment.verdict, ambiguous.assessment.failed[0])

    for case, expected in EXPECTED.items():
        status = "ok" if found[case] == expected else "MISMATCH"
        print(f"{status:8} {case:10} {found[case]}")
    if found != EXPECTED:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
