"""Check a generated dataset against its hidden labels."""

import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from eval.generator.codec import raw_row_hash, sha256_bytes
from eval.generator.spec import (
    ALLOWED_FILES,
    AMBIGUOUS,
    AMOUNT_GAP,
    BATCH,
    CONFLICTING,
    CONSISTENT,
    CREDIT,
    CURRENCIES,
    DATE_GAP,
    DATE_WINDOW_DAYS,
    DEBIT,
    DIRECTIONS,
    DISPOSITIONS,
    DUPLICATE_BANK,
    DUPLICATE_LEDGER,
    EXACT,
    FUZZY_COUNTERPARTY,
    FUZZY_REFERENCE,
    GENERATOR_VERSION,
    HASH_FIELDS,
    IDENTICAL_AMOUNTS,
    INPUT_FILES,
    INPUT_MANIFEST,
    LABEL_FILE,
    LABEL_MANIFEST,
    LEAK_TOKENS,
    MISSING_BANK,
    MISSING_INVOICE,
    MISSING_LEDGER,
    MULTI_LEDGER,
    PARTIAL,
    SCENARIO_TYPES,
    SCHEMA_VERSION,
    SIGN_CONVENTION,
    SIMILAR,
    SMALL_DATE,
    SOURCE_BANK,
    SOURCE_INVOICE,
    SOURCE_LEDGER,
    SOURCES,
    SPLIT,
    UNMATCHED,
)

FULL_MATCHES = {
    EXACT,
    CONSISTENT,
    FUZZY_COUNTERPARTY,
    FUZZY_REFERENCE,
    SMALL_DATE,
    SPLIT,
    BATCH,
    MULTI_LEDGER,
    SIMILAR,
    IDENTICAL_AMOUNTS,
}
MISSING = {
    MISSING_BANK: SOURCE_BANK,
    MISSING_LEDGER: SOURCE_LEDGER,
    MISSING_INVOICE: SOURCE_INVOICE,
}
DUPLICATES = {DUPLICATE_BANK: SOURCE_BANK, DUPLICATE_LEDGER: SOURCE_LEDGER}


class DatasetError(Exception):
    """The dataset failed validation. The message lists the failures."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


def validate_directory(path: Path) -> dict[str, Any]:
    """Validate one dataset directory and return the loaded documents."""
    root = path.resolve()
    errors: list[str] = []
    _check_tree(root, errors)
    if errors:
        raise DatasetError(errors)
    documents = _load(root, errors)
    if errors:
        raise DatasetError(errors)
    _check_documents(root, documents, errors)
    if errors:
        raise DatasetError(errors)
    return documents


def _check_tree(root: Path, errors: list[str]) -> None:
    if not root.is_dir():
        errors.append("Dataset path is not a directory.")
        return
    found = {item.relative_to(root).as_posix() for item in root.rglob("*") if item.is_file()}
    extra = sorted(found - ALLOWED_FILES)
    missing = sorted(ALLOWED_FILES - found)
    if extra:
        errors.append("Unexpected files: " + ", ".join(extra))
    if missing:
        errors.append("Missing files: " + ", ".join(missing))


def _load(root: Path, errors: list[str]) -> dict[str, Any]:
    loaded: dict[str, Any] = {}
    for name in sorted(ALLOWED_FILES):
        file_path = root / name
        try:
            loaded[name] = json.loads(file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            errors.append(f"{name} is not JSON.")
    return loaded


def _check_documents(root: Path, documents: dict[str, Any], errors: list[str]) -> None:
    inputs = {}
    by_id: dict[str, dict[str, Any]] = {}
    for source, relative in INPUT_FILES.items():
        document = documents[relative]
        if document.get("schema_version") != SCHEMA_VERSION or document.get("source_type") != source:
            errors.append(f"{relative} has the wrong schema or source.")
            continue
        records = document.get("records")
        if not isinstance(records, list):
            errors.append(f"{relative} has no record list.")
            continue
        inputs[source] = records
        for record in records:
            _check_record(relative, record, source, by_id, errors)
    _check_hashes(root, documents, errors)
    labels = documents[LABEL_FILE]
    if labels.get("schema_version") != SCHEMA_VERSION:
        errors.append("Labels use an unexpected schema version.")
    if labels.get("sign_convention") != SIGN_CONVENTION:
        errors.append("Labels use an unexpected sign convention.")
    if labels.get("date_window_days") != DATE_WINDOW_DAYS:
        errors.append("Labels use an unexpected date window.")
    cases = labels.get("cases")
    if not isinstance(cases, list):
        errors.append("Labels have no case list.")
        return
    _check_cases(cases, by_id, errors)
    _check_leak(root, errors)
    manifest = documents[INPUT_MANIFEST]
    if manifest.get("generator_version") != GENERATOR_VERSION:
        errors.append("Input manifest generator version does not match this package.")
    counts = manifest.get("counts") or {}
    for source in SOURCES:
        if counts.get(source) != len(inputs.get(source, [])):
            errors.append(f"Manifest count does not match {source}.")
    total = sum(len(inputs.get(source, [])) for source in SOURCES)
    if counts.get("total") != total:
        errors.append("Manifest total does not match the input records.")
    if counts.get("scenarios") != len(cases):
        errors.append("Manifest scenario count does not match the labels.")


def _check_record(relative: str, record: Any, source: str, by_id: dict[str, dict[str, Any]], errors: list[str]) -> None:
    if not isinstance(record, dict):
        errors.append(f"{relative} contains a non-object record.")
        return
    missing = [field for field in (*HASH_FIELDS, "record_id", "raw_row_hash") if field not in record]
    if missing:
        errors.append(f"{relative} record is missing {', '.join(missing)}.")
        return
    record_id = record["record_id"]
    if not isinstance(record_id, str) or not record_id.startswith("rec-") or record_id in by_id:
        errors.append(f"Record id is missing, duplicated, or not opaque: {record_id!r}.")
        return
    if record["source_type"] != source:
        errors.append(f"{record_id} is in the wrong source file.")
    amount = record["amount_cents"]
    if type(amount) is not int or amount <= 0:
        errors.append(f"{record_id} amount must be a positive integer number of cents.")
    if record["currency"] not in CURRENCIES:
        errors.append(f"{record_id} currency is not allowed.")
    if record["direction"] not in DIRECTIONS:
        errors.append(f"{record_id} direction is not debit or credit.")
    try:
        date.fromisoformat(record["booked_on"])
    except (TypeError, ValueError):
        errors.append(f"{record_id} date is not parseable.")
    if not isinstance(record["counterparty"], str) or not record["counterparty"].strip():
        errors.append(f"{record_id} counterparty is empty.")
    if not isinstance(record["reference"], str) or not record["reference"].strip():
        errors.append(f"{record_id} reference is empty.")
    account_id = record["account_id"]
    if source == SOURCE_BANK:
        if not isinstance(account_id, str) or not account_id.startswith("SYN-") or len(account_id) != 12:
            errors.append(f"{record_id} bank account identifier must use the SYN- prefix.")
    elif account_id is not None:
        errors.append(f"{record_id} account identifier belongs only on a bank record.")
    if record["raw_row_hash"] != raw_row_hash(record):
        errors.append(f"{record_id} raw-row hash does not match its financial fields.")
    by_id[record_id] = record


def _check_hashes(root: Path, documents: dict[str, Any], errors: list[str]) -> None:
    input_hashes = {}
    for relative in INPUT_FILES.values():
        digest = sha256_bytes((root / relative).read_bytes())
        input_hashes[relative] = digest
        recorded = (documents[INPUT_MANIFEST].get("file_hashes") or {}).get(relative)
        if recorded != digest:
            errors.append(f"Input manifest hash does not match {relative}.")
        label_recorded = (documents[LABEL_MANIFEST].get("file_hashes") or {}).get(relative)
        if label_recorded != digest:
            errors.append(f"Label manifest hash does not match {relative}.")
    label_digest = sha256_bytes((root / LABEL_FILE).read_bytes())
    if (documents[LABEL_MANIFEST].get("file_hashes") or {}).get(LABEL_FILE) != label_digest:
        errors.append("Label manifest hash does not match the label file.")
    if documents[INPUT_MANIFEST].get("file_hashes") != input_hashes:
        errors.append("Input manifest lists a different set of input files.")


def _check_cases(cases: list[Any], by_id: dict[str, dict[str, Any]], errors: list[str]) -> None:
    seen: dict[str, str] = {}
    allocated: dict[str, int] = defaultdict(int)
    for case in cases:
        if not isinstance(case, dict):
            errors.append("A label case is not an object.")
            continue
        scenario_id = str(case.get("scenario_id"))
        scenario_type = case.get("scenario_type")
        member_ids = _member_ids(case)
        if len(member_ids) != len(set(member_ids)):
            errors.append(f"{scenario_id} repeats a record.")
        for record_id in member_ids:
            if record_id not in by_id:
                errors.append(f"{scenario_id} cites a record that is not in the inputs.")
            elif record_id in seen:
                errors.append(f"{record_id} is accounted for in more than one scenario.")
            else:
                seen[record_id] = scenario_id
        _check_allocations(case, by_id, allocated, errors)
        _check_scenario(case, by_id, errors)
        if case.get("disposition") not in DISPOSITIONS:
            errors.append(f"{scenario_id} disposition is not recognized.")
        if scenario_type not in SCENARIO_TYPES:
            errors.append(f"{scenario_id} scenario type is not recognized.")
    missing_ids = sorted(set(by_id) - set(seen))
    if missing_ids:
        errors.append(f"{len(missing_ids)} input records are absent from the ground truth.")
    for record_id, used_amount in allocated.items():
        record = by_id.get(record_id)
        if record is not None and used_amount > record["amount_cents"]:
            errors.append(f"{record_id} is allocated more than its amount.")


def _member_ids(case: dict[str, Any]) -> list[str]:
    found = []
    for group in case.get("groups") or []:
        found.extend(group.get("record_ids") or [])
    found.extend(case.get("candidate_record_ids") or [])
    found.extend(case.get("unmatched_record_ids") or [])
    return found


def _check_allocations(case: dict[str, Any], by_id: dict[str, dict[str, Any]], allocated: dict[str, int], errors: list[str]) -> None:
    for group in case.get("groups") or []:
        members = set(group.get("record_ids") or [])
        for allocation in group.get("allocations") or []:
            record_id = allocation.get("record_id")
            invoice_id = allocation.get("invoice_id")
            amount = allocation.get("amount_cents")
            if record_id not in members or invoice_id not in members:
                errors.append(f"{case.get('scenario_id')} allocation cites a record outside its group.")
                continue
            if type(amount) is not int or amount <= 0:
                errors.append(f"{case.get('scenario_id')} allocation amount must be a positive integer.")
                continue
            if by_id.get(invoice_id, {}).get("source_type") != SOURCE_INVOICE:
                errors.append(f"{case.get('scenario_id')} allocation invoice is not an invoice.")
            allocated[record_id] += amount
        for record_id in members:
            if sum(1 for group_item in (case.get("groups") or []) if record_id in (group_item.get("record_ids") or [])) > 1:
                errors.append(f"{record_id} is in more than one matched group.")


def _records(ids: list[str], by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return [by_id[record_id] for record_id in ids if record_id in by_id]


def _sums(group: dict[str, Any]) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for allocation in group.get("allocations") or []:
        totals[allocation["record_id"]] += allocation["amount_cents"]
    return totals


def _source_totals(totals: dict[str, int], by_id: dict[str, dict[str, Any]]) -> dict[str, int]:
    by_source: dict[str, int] = defaultdict(int)
    for record_id, amount in totals.items():
        by_source[by_id[record_id]["source_type"]] += amount
    return by_source


def _check_directions(records: list[dict[str, Any]], errors: list[str], scenario_id: str) -> None:
    invoices = [record for record in records if record["source_type"] == SOURCE_INVOICE]
    if not invoices:
        return
    payable = invoices[0]["direction"] == CREDIT
    if any(record["direction"] != invoices[0]["direction"] for record in invoices):
        errors.append(f"{scenario_id} mixes invoice directions.")
    for record in records:
        if record["source_type"] == SOURCE_BANK and record["direction"] != (DEBIT if payable else CREDIT):
            errors.append(f"{scenario_id} bank direction does not settle the invoice.")
        if record["source_type"] == SOURCE_LEDGER and record["direction"] != (CREDIT if payable else DEBIT):
            errors.append(f"{scenario_id} ledger direction does not settle the invoice.")


def _check_scenario(case: dict[str, Any], by_id: dict[str, dict[str, Any]], errors: list[str]) -> None:
    scenario_type = case.get("scenario_type")
    scenario_id = str(case.get("scenario_id"))
    groups = case.get("groups") or []
    if scenario_type in FULL_MATCHES:
        _expect(case, errors, disposition="matched", exception_type=None, review_required=False, outstanding_cents=0, discrepancy_cents=0)
        if case.get("candidate_record_ids") or case.get("unmatched_record_ids") or case.get("duplicate_record_ids"):
            errors.append(f"{scenario_id} matched case includes exception-only ids.")
        for group in groups:
            totals = _sums(group)
            members = _records(group.get("record_ids") or [], by_id)
            _check_directions(members, errors, scenario_id)
            for record in members:
                if totals.get(record["record_id"], 0) != record["amount_cents"]:
                    errors.append(f"{scenario_id} does not fully allocate {record['record_id']}.")
            source_totals = _source_totals(totals, by_id)
            if set(source_totals) != set(SOURCES) or len(set(source_totals.values())) != 1:
                errors.append(f"{scenario_id} sources do not balance.")
        if scenario_type == SMALL_DATE:
            gap = case.get("date_gap_days")
            if type(gap) is not int or not 0 < gap < DATE_WINDOW_DAYS:
                errors.append(f"{scenario_id} small date gap is outside the accepted window.")
            else:
                dated = _records(groups[0]["record_ids"], by_id)
                bank = next(record for record in dated if record["source_type"] == SOURCE_BANK)
                invoice = next(record for record in dated if record["source_type"] == SOURCE_INVOICE)
                actual = abs((date.fromisoformat(bank["booked_on"]) - date.fromisoformat(invoice["booked_on"])).days)
                if actual != gap:
                    errors.append(f"{scenario_id} labeled date gap does not match the records.")
        if scenario_type == IDENTICAL_AMOUNTS:
            amounts = []
            names = []
            for group in groups:
                invoices = [by_id[record_id] for record_id in group["record_ids"] if by_id[record_id]["source_type"] == SOURCE_INVOICE]
                amounts.append(invoices[0]["amount_cents"])
                names.append(invoices[0]["counterparty"])
            if len(groups) != 3 or len(set(amounts)) != 1 or len(names) != len(set(names)):
                errors.append(f"{scenario_id} identical-amount groups are not separate counterparties.")
        if scenario_type == SIMILAR and len(groups) < 2:
            errors.append(f"{scenario_id} similar-counterparty case needs two groups.")
    elif scenario_type == PARTIAL:
        _expect(case, errors, disposition="matched", exception_type=None, review_required=False, discrepancy_cents=0)
        outstanding = case.get("outstanding_cents")
        if type(outstanding) is not int or outstanding <= 0:
            errors.append(f"{scenario_id} partial payment has no outstanding balance.")
        if len(groups) != 1:
            errors.append(f"{scenario_id} partial payment should be one group.")
            return
        totals = _sums(groups[0])
        members = _records(groups[0]["record_ids"], by_id)
        _check_directions(members, errors, scenario_id)
        invoice = next(record for record in members if record["source_type"] == SOURCE_INVOICE)
        bank = next(record for record in members if record["source_type"] == SOURCE_BANK)
        ledger = next(record for record in members if record["source_type"] == SOURCE_LEDGER)
        if totals.get(bank["record_id"]) != bank["amount_cents"] or totals.get(ledger["record_id"]) != ledger["amount_cents"]:
            errors.append(f"{scenario_id} partial cash records are not fully allocated.")
        if totals.get(invoice["record_id"], 0) + outstanding != invoice["amount_cents"]:
            errors.append(f"{scenario_id} outstanding balance does not equal the unpaid invoice amount.")
        if bank["amount_cents"] != totals.get(invoice["record_id"]):
            errors.append(f"{scenario_id} partial payment does not equal the allocated invoice amount.")
    elif scenario_type in DUPLICATES:
        _expect(case, errors, disposition="exception", exception_type=scenario_type, review_required=True, outstanding_cents=0, discrepancy_cents=0)
        duplicate_ids = case.get("duplicate_record_ids") or []
        if len(duplicate_ids) != 2:
            errors.append(f"{scenario_id} duplicate set must contain two records and no chosen survivor.")
            return
        left, right = _records(duplicate_ids, by_id)
        if any(left[field] != right[field] for field in HASH_FIELDS):
            errors.append(f"{scenario_id} duplicate rows are not the same financial record.")
        counted = case.get("counted_once_cents")
        if counted != left["amount_cents"]:
            errors.append(f"{scenario_id} duplicate amount would inflate the reconciled total.")
        totals = _sums(groups[0]) if groups else {}
        if any(record_id in totals for record_id in duplicate_ids):
            errors.append(f"{scenario_id} allocates a duplicate row.")
        source = DUPLICATES[scenario_type]
        if left["source_type"] != source:
            errors.append(f"{scenario_id} duplicate source does not match its exception type.")
        others = [record_id for record_id in groups[0]["record_ids"] if record_id not in duplicate_ids]
        if any(totals.get(record_id) != counted for record_id in others):
            errors.append(f"{scenario_id} non-duplicate records are not allocated once.")
    elif scenario_type in MISSING:
        _expect(case, errors, disposition="exception", exception_type=scenario_type, review_required=True, outstanding_cents=0, discrepancy_cents=0)
        absent = MISSING[scenario_type]
        members = _records(_member_ids(case), by_id)
        if any(record["source_type"] == absent for record in members):
            errors.append(f"{scenario_id} invents the missing source.")
        if any((group.get("allocations") or []) for group in groups):
            errors.append(f"{scenario_id} allocates a settlement with a missing source.")
        if {record["source_type"] for record in members} != set(SOURCES) - {absent}:
            errors.append(f"{scenario_id} is missing more than one source.")
    elif scenario_type == AMOUNT_GAP:
        _expect_open(case, errors, "exception", AMOUNT_GAP)
        members = _records(groups[0]["record_ids"], by_id) if groups else []
        bank = next(record for record in members if record["source_type"] == SOURCE_BANK)
        invoice = next(record for record in members if record["source_type"] == SOURCE_INVOICE)
        if abs(bank["amount_cents"] - invoice["amount_cents"]) != case.get("discrepancy_cents"):
            errors.append(f"{scenario_id} discrepancy amount is wrong.")
        if bank["reference"] != invoice["reference"] or bank["counterparty"] != invoice["counterparty"]:
            errors.append(f"{scenario_id} amount discrepancy is not the same reference and counterparty.")
    elif scenario_type == DATE_GAP:
        _expect_open(case, errors, "exception", DATE_GAP)
        members = _records(groups[0]["record_ids"], by_id) if groups else []
        bank = next(record for record in members if record["source_type"] == SOURCE_BANK)
        invoice = next(record for record in members if record["source_type"] == SOURCE_INVOICE)
        gap = (date.fromisoformat(bank["booked_on"]) - date.fromisoformat(invoice["booked_on"])).days
        if abs(gap) != case.get("date_gap_days") or abs(gap) <= DATE_WINDOW_DAYS:
            errors.append(f"{scenario_id} date gap is inside the accepted window or mislabeled.")
        if bank["amount_cents"] != invoice["amount_cents"]:
            errors.append(f"{scenario_id} date discrepancy also changes the amount.")
    elif scenario_type == AMBIGUOUS:
        _expect_open(case, errors, "needs_review", AMBIGUOUS)
        if groups:
            errors.append(f"{scenario_id} ambiguous case chooses a group.")
        candidates = _records(case.get("candidate_record_ids") or [], by_id)
        invoices = [record for record in candidates if record["source_type"] == SOURCE_INVOICE]
        if len(invoices) < 2 or len({record["amount_cents"] for record in invoices}) != 1:
            errors.append(f"{scenario_id} ambiguous case needs multiple equal invoices.")
        if len({record["counterparty"] for record in invoices}) != 1:
            errors.append(f"{scenario_id} ambiguous invoices do not share a counterparty.")
        bank = next(record for record in candidates if record["source_type"] == SOURCE_BANK)
        if bank["reference"] in {record["reference"] for record in invoices}:
            errors.append(f"{scenario_id} ambiguous bank reference identifies one invoice.")
    elif scenario_type == CONFLICTING:
        _expect_open(case, errors, "needs_review", CONFLICTING)
        if groups:
            errors.append(f"{scenario_id} conflicting case chooses a group.")
        candidates = _records(case.get("candidate_record_ids") or [], by_id)
        invoices = [record for record in candidates if record["source_type"] == SOURCE_INVOICE]
        if len(invoices) < 2 or len({record["amount_cents"] for record in invoices}) < 2:
            errors.append(f"{scenario_id} conflicting invoices do not disagree on amount.")
        if case.get("discrepancy_cents") != abs(invoices[0]["amount_cents"] - invoices[1]["amount_cents"]):
            errors.append(f"{scenario_id} conflicting discrepancy amount is wrong.")
    elif scenario_type == UNMATCHED:
        _expect(case, errors, disposition="exception", exception_type=UNMATCHED, review_required=False, outstanding_cents=0, discrepancy_cents=0)
        if groups or case.get("candidate_record_ids"):
            errors.append(f"{scenario_id} unmatched case still proposes a link.")
        members = _records(case.get("unmatched_record_ids") or [], by_id)
        if len({record["counterparty"] for record in members}) != len(members):
            errors.append(f"{scenario_id} unmatched records share a counterparty.")


def _expect(case: dict[str, Any], errors: list[str], **expected: Any) -> None:
    scenario_id = case.get("scenario_id")
    for key, value in expected.items():
        if case.get(key) != value:
            errors.append(f"{scenario_id} {key} is {case.get(key)!r}.")


def _expect_open(case: dict[str, Any], errors: list[str], disposition: str, exception_type: str) -> None:
    _expect(
        case,
        errors,
        disposition=disposition,
        exception_type=exception_type,
        review_required=True,
        outstanding_cents=0,
    )
    if any((group.get("allocations") or []) for group in (case.get("groups") or [])):
        errors.append(f"{case.get('scenario_id')} forces a settlement without sufficient evidence.")


def _check_leak(root: Path, errors: list[str]) -> None:
    for relative in (*INPUT_FILES.values(), INPUT_MANIFEST):
        text = (root / relative).read_text(encoding="utf-8")
        for token in LEAK_TOKENS:
            if token in text:
                errors.append(f"{relative} contains label token {token}.")
