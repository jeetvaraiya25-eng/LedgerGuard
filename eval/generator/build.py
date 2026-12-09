"""Build synthetic cases from a seed. Labels stay out of the input records."""

import hashlib
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from eval.generator.catalog import PARTIES, Party
from eval.generator.codec import fisher_yates, raw_row_hash
from eval.generator.spec import (
    AMBIGUOUS,
    AMOUNT_GAP,
    BATCH,
    CONFLICTING,
    CONSISTENT,
    CREDIT,
    CURRENCY,
    DATE_GAP,
    DATE_ORIGIN_ISO,
    DATE_WINDOW_DAYS,
    DEBIT,
    DUPLICATE_BANK,
    DUPLICATE_LEDGER,
    EXACT,
    FUZZY_COUNTERPARTY,
    FUZZY_REFERENCE,
    GENERATOR_VERSION,
    IDENTICAL_AMOUNTS,
    MISSING_BANK,
    MISSING_INVOICE,
    MISSING_LEDGER,
    MULTI_LEDGER,
    PARTIAL,
    PRESET_TARGETS,
    RECORD_COUNTS,
    SCHEMA_VERSION,
    SIGN_CONVENTION,
    SIMILAR,
    SMALL_DATE,
    SOURCE_BANK,
    SOURCE_INVOICE,
    SOURCE_LEDGER,
    SPLIT,
    UNMATCHED,
    WEIGHTS,
)

DESCRIPTIONS = {
    (SOURCE_BANK, DEBIT): "Cash withdrawal posted",
    (SOURCE_BANK, CREDIT): "Cash deposit posted",
    (SOURCE_LEDGER, DEBIT): "Cash receipt posted",
    (SOURCE_LEDGER, CREDIT): "Cash disbursement posted",
    (SOURCE_INVOICE, DEBIT): "Customer invoice issued",
    (SOURCE_INVOICE, CREDIT): "Supplier invoice received",
}


@dataclass
class RecordDraft:
    source_type: str
    amount_cents: int
    currency: str
    booked_on: str
    counterparty: str
    reference: str
    description: str
    direction: str
    account_id: str | None
    record_id: str = ""

    def as_dict(self) -> dict[str, Any]:
        body = {
            "account_id": self.account_id,
            "amount_cents": self.amount_cents,
            "booked_on": self.booked_on,
            "counterparty": self.counterparty,
            "currency": self.currency,
            "description": self.description,
            "direction": self.direction,
            "record_id": self.record_id,
            "reference": self.reference,
            "source_type": self.source_type,
        }
        body["raw_row_hash"] = raw_row_hash(body)
        return body


@dataclass
class AllocationDraft:
    record_index: int
    amount_cents: int
    invoice_index: int


@dataclass
class GroupDraft:
    record_indexes: list[int]
    allocations: list[AllocationDraft] = field(default_factory=list)
    group_id: str = ""


@dataclass
class CaseDraft:
    scenario_type: str
    disposition: str
    exception_type: str | None
    review_required: bool
    records: list[RecordDraft]
    groups: list[GroupDraft] = field(default_factory=list)
    outstanding_cents: int = 0
    discrepancy_cents: int = 0
    date_gap_days: int = 0
    candidate_indexes: list[int] = field(default_factory=list)
    duplicate_indexes: list[int] = field(default_factory=list)
    counted_once_cents: int = 0
    unmatched_indexes: list[int] = field(default_factory=list)
    scenario_id: str = ""


def scenario_count_for(preset: str, difficulty: str) -> int:
    """Choose how many scenarios to draw so the expanded total is near the preset."""
    weights = WEIGHTS[difficulty]
    weight_total = sum(weights.values())
    average = sum(weights[name] * RECORD_COUNTS[name] for name in weights) / weight_total
    return max(1, round(PRESET_TARGETS[preset] / average))


def _rng_for(config: dict[str, Any]) -> random.Random:
    material = "|".join(
        [
            GENERATOR_VERSION,
            str(SCHEMA_VERSION),
            str(config["seed"]),
            config["split"],
            config["difficulty"],
            str(config["scenario_count"]),
            str(int(config["cover_scenarios"])),
            str(config["date_window_days"]),
        ]
    )
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _new_id(rng: random.Random, prefix: str, used: set[str]) -> str:
    while True:
        value = f"{prefix}-{rng.getrandbits(48):012x}"
        if value not in used:
            used.add(value)
            return value


class _Factory:
    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        origin = date.fromisoformat(DATE_ORIGIN_ISO)
        self.origin = origin
        self.account_id = f"SYN-{rng.randint(0, 99_999_999):08d}"
        self._refs: set[str] = set()

    def party(self) -> Party:
        return self.rng.choice(PARTIES)

    def amount(self) -> int:
        return self.rng.randint(20, 4800) * 100

    def on_day(self, offset: int = 0) -> str:
        base = self.rng.randint(0, 120)
        return (self.origin + timedelta(days=base + offset)).isoformat()

    def reference(self) -> str:
        while True:
            number = self.rng.randint(0, 99_999)
            forms = {f"INV-{number:05d}", f"INV{number:05d}", f"INV {number:05d}"}
            if self._refs.isdisjoint(forms):
                self._refs.update(forms)
                return f"INV-{number:05d}"

    def pay_reference(self) -> str:
        while True:
            value = f"PAY-{self.rng.randint(0, 99_999):05d}"
            if value not in self._refs:
                self._refs.add(value)
                return value

    def record(
        self,
        source: str,
        amount: int,
        booked_on: str,
        counterparty: str,
        reference: str,
        direction: str,
    ) -> RecordDraft:
        return RecordDraft(
            source_type=source,
            amount_cents=amount,
            currency=CURRENCY,
            booked_on=booked_on,
            counterparty=counterparty,
            reference=reference,
            description=DESCRIPTIONS[(source, direction)],
            direction=direction,
            account_id=self.account_id if source == SOURCE_BANK else None,
        )

    def payable(self) -> bool:
        return self.rng.randrange(2) == 0

    def trio(
        self,
        *,
        amount: int,
        booked_on: str,
        counterparty: str,
        reference: str,
        payable: bool,
        bank_on: str | None = None,
        ledger_on: str | None = None,
        bank_reference: str | None = None,
        ledger_reference: str | None = None,
        bank_counterparty: str | None = None,
        ledger_counterparty: str | None = None,
        invoice_amount: int | None = None,
    ) -> list[RecordDraft]:
        invoice_direction = CREDIT if payable else DEBIT
        bank_direction = DEBIT if payable else CREDIT
        ledger_direction = CREDIT if payable else DEBIT
        return [
            self.record(SOURCE_BANK, amount, bank_on or booked_on, bank_counterparty or counterparty, bank_reference or reference, bank_direction),
            self.record(SOURCE_LEDGER, amount, ledger_on or booked_on, ledger_counterparty or counterparty, ledger_reference or reference, ledger_direction),
            self.record(SOURCE_INVOICE, invoice_amount if invoice_amount is not None else amount, booked_on, counterparty, reference, invoice_direction),
        ]


def _full_group(indexes: list[int], invoice_index: int) -> GroupDraft:
    return GroupDraft(
        record_indexes=list(indexes),
        allocations=[AllocationDraft(index, -1, invoice_index) for index in indexes],
    )


def _fill_full_amounts(case: CaseDraft) -> None:
    """Replace the -1 placeholder with each record's own amount."""
    for group in case.groups:
        for allocation in group.allocations:
            if allocation.amount_cents < 0:
                allocation.amount_cents = case.records[allocation.record_index].amount_cents


def _matched(scenario_type: str, records: list[RecordDraft], invoice_index: int = 2) -> CaseDraft:
    case = CaseDraft(
        scenario_type=scenario_type,
        disposition="matched",
        exception_type=None,
        review_required=False,
        records=records,
        groups=[_full_group(list(range(len(records))), invoice_index)],
    )
    _fill_full_amounts(case)
    return case


def _build_exact(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    return _matched(EXACT, factory.trio(amount=factory.amount(), booked_on=booked, counterparty=party.canonical, reference=factory.reference(), payable=True))


def _build_consistent(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    return _matched(
        CONSISTENT,
        factory.trio(amount=factory.amount(), booked_on=booked, counterparty=party.canonical, reference=factory.reference(), payable=False),
    )


def _build_fuzzy_counterparty(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    reference = factory.reference()
    amount = factory.amount()
    records = factory.trio(
        amount=amount,
        booked_on=booked,
        counterparty=party.canonical,
        reference=reference,
        payable=factory.payable(),
        bank_counterparty=party.fuzzy,
        ledger_counterparty=party.canonical,
    )
    return _matched(FUZZY_COUNTERPARTY, records)


def _build_fuzzy_reference(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    canonical = factory.reference()
    number = canonical.split("-", 1)[1]
    amount = factory.amount()
    records = factory.trio(
        amount=amount,
        booked_on=booked,
        counterparty=party.canonical,
        reference=canonical,
        payable=factory.payable(),
        bank_reference=f"INV{number}",
        ledger_reference=f"INV {number}",
    )
    return _matched(FUZZY_REFERENCE, records)


def _build_small_date(factory: _Factory) -> CaseDraft:
    party = factory.party()
    gap = factory.rng.randint(1, DATE_WINDOW_DAYS - 1)
    booked = factory.on_day()
    amount = factory.amount()
    reference = factory.reference()
    records = factory.trio(
        amount=amount,
        booked_on=booked,
        counterparty=party.canonical,
        reference=reference,
        payable=factory.payable(),
        bank_on=(date.fromisoformat(booked) + timedelta(days=gap)).isoformat(),
    )
    case = _matched(SMALL_DATE, records)
    case.date_gap_days = gap
    return case


def _build_split(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = date.fromisoformat(factory.on_day())
    reference = factory.reference()
    parts = [factory.rng.randint(20, 800) * 100 for _ in range(3)]
    invoice_amount = sum(parts)
    records = []
    for index, part in enumerate(parts):
        posted = (booked + timedelta(days=index)).isoformat()
        records.append(factory.record(SOURCE_BANK, part, posted, party.canonical, reference, DEBIT))
    for index, part in enumerate(parts):
        posted = (booked + timedelta(days=index)).isoformat()
        records.append(factory.record(SOURCE_LEDGER, part, posted, party.canonical, reference, CREDIT))
    records.append(factory.record(SOURCE_INVOICE, invoice_amount, booked.isoformat(), party.canonical, reference, CREDIT))
    return _matched(SPLIT, records, 6)


def _build_batch(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    payable = True
    parts = [factory.rng.randint(20, 1200) * 100 for _ in range(3)]
    total = sum(parts)
    bank_reference = factory.reference()
    records = [
        factory.record(SOURCE_BANK, total, booked, party.canonical, bank_reference, DEBIT),
        factory.record(SOURCE_LEDGER, total, booked, party.canonical, bank_reference, CREDIT),
    ]
    invoice_indexes = []
    for part in parts:
        invoice_indexes.append(len(records))
        records.append(factory.record(SOURCE_INVOICE, part, booked, party.canonical, factory.reference(), CREDIT))
    allocations = []
    for invoice_index, part in zip(invoice_indexes, parts, strict=True):
        allocations.append(AllocationDraft(0, part, invoice_index))
        allocations.append(AllocationDraft(1, part, invoice_index))
        allocations.append(AllocationDraft(invoice_index, part, invoice_index))
    return CaseDraft(
        scenario_type=BATCH,
        disposition="matched",
        exception_type=None,
        review_required=False,
        records=records,
        groups=[GroupDraft([0, 1, *invoice_indexes], allocations)],
    )


def _build_multi_ledger(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    reference = factory.reference()
    parts = [factory.rng.randint(15, 900) * 100 for _ in range(3)]
    total = sum(parts)
    records = [factory.record(SOURCE_BANK, total, booked, party.canonical, reference, DEBIT)]
    for part in parts:
        records.append(factory.record(SOURCE_LEDGER, part, booked, party.canonical, reference, CREDIT))
    records.append(factory.record(SOURCE_INVOICE, total, booked, party.canonical, reference, CREDIT))
    invoice_index = 4
    allocations = [AllocationDraft(0, total, invoice_index), AllocationDraft(invoice_index, total, invoice_index)]
    for index, part in enumerate(parts, start=1):
        allocations.append(AllocationDraft(index, part, invoice_index))
    return CaseDraft(
        scenario_type=MULTI_LEDGER,
        disposition="matched",
        exception_type=None,
        review_required=False,
        records=records,
        groups=[GroupDraft(list(range(5)), allocations)],
    )


def _build_partial(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    reference = factory.reference()
    invoice_amount = factory.rng.randint(80, 4000) * 100
    paid = factory.rng.randint(20, (invoice_amount // 100) - 20) * 100
    records = factory.trio(
        amount=paid,
        booked_on=booked,
        counterparty=party.canonical,
        reference=reference,
        payable=True,
        invoice_amount=invoice_amount,
    )
    allocations = [
        AllocationDraft(0, paid, 2),
        AllocationDraft(1, paid, 2),
        AllocationDraft(2, paid, 2),
    ]
    return CaseDraft(
        scenario_type=PARTIAL,
        disposition="matched",
        exception_type=None,
        review_required=False,
        records=records,
        groups=[GroupDraft([0, 1, 2], allocations)],
        outstanding_cents=invoice_amount - paid,
    )


def _build_similar(factory: _Factory) -> CaseDraft:
    party = factory.party()
    groups = []
    records: list[RecordDraft] = []
    for name in (party.canonical, party.similar):
        start = len(records)
        trio = factory.trio(
            amount=factory.amount(),
            booked_on=factory.on_day(),
            counterparty=name,
            reference=factory.reference(),
            payable=True,
        )
        records.extend(trio)
        groups.append(_full_group([start, start + 1, start + 2], start + 2))
    case = CaseDraft(
        scenario_type=SIMILAR,
        disposition="matched",
        exception_type=None,
        review_required=False,
        records=records,
        groups=groups,
    )
    _fill_full_amounts(case)
    return case


def _build_identical_amounts(factory: _Factory) -> CaseDraft:
    amount = factory.amount()
    groups = []
    records: list[RecordDraft] = []
    used_names: set[str] = set()
    while len(groups) < 3:
        party = factory.party()
        if party.canonical in used_names:
            continue
        used_names.add(party.canonical)
        start = len(records)
        records.extend(
            factory.trio(
                amount=amount,
                booked_on=factory.on_day(),
                counterparty=party.canonical,
                reference=factory.reference(),
                payable=False,
            )
        )
        groups.append(_full_group([start, start + 1, start + 2], start + 2))
    case = CaseDraft(
        scenario_type=IDENTICAL_AMOUNTS,
        disposition="matched",
        exception_type=None,
        review_required=False,
        records=records,
        groups=groups,
    )
    _fill_full_amounts(case)
    return case


def _build_duplicate(factory: _Factory, scenario_type: str, source: str) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    reference = factory.reference()
    amount = factory.amount()
    records = factory.trio(amount=amount, booked_on=booked, counterparty=party.canonical, reference=reference, payable=True)
    original = records[0] if source == SOURCE_BANK else records[1]
    copy = RecordDraft(
        source_type=original.source_type,
        amount_cents=original.amount_cents,
        currency=original.currency,
        booked_on=original.booked_on,
        counterparty=original.counterparty,
        reference=original.reference,
        description=original.description,
        direction=original.direction,
        account_id=original.account_id,
    )
    records.append(copy)
    duplicate_indexes = [0 if source == SOURCE_BANK else 1, len(records) - 1]
    kept = [1, 2] if source == SOURCE_BANK else [0, 2]
    allocations = [AllocationDraft(index, amount, 2) for index in kept]
    return CaseDraft(
        scenario_type=scenario_type,
        disposition="exception",
        exception_type=scenario_type,
        review_required=True,
        records=records,
        groups=[GroupDraft([0, 1, 2, 3], allocations)],
        duplicate_indexes=duplicate_indexes,
        counted_once_cents=amount,
    )


def _build_missing(factory: _Factory, scenario_type: str, absent: str) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    reference = factory.reference()
    amount = factory.amount()
    trio = factory.trio(amount=amount, booked_on=booked, counterparty=party.canonical, reference=reference, payable=True)
    records = [record for record in trio if record.source_type != absent]
    return CaseDraft(
        scenario_type=scenario_type,
        disposition="exception",
        exception_type=scenario_type,
        review_required=True,
        records=records,
        groups=[GroupDraft(list(range(len(records))), [])],
    )


def _build_amount_gap(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    reference = factory.reference()
    amount = factory.amount()
    gap = factory.rng.randint(5, 80) * 100
    records = factory.trio(
        amount=amount,
        booked_on=booked,
        counterparty=party.canonical,
        reference=reference,
        payable=True,
        invoice_amount=amount + gap,
    )
    return CaseDraft(
        scenario_type=AMOUNT_GAP,
        disposition="exception",
        exception_type=AMOUNT_GAP,
        review_required=True,
        records=records,
        groups=[GroupDraft([0, 1, 2], [])],
        discrepancy_cents=gap,
    )


def _build_date_gap(factory: _Factory) -> CaseDraft:
    party = factory.party()
    gap = factory.rng.randint(DATE_WINDOW_DAYS + 7, 40)
    booked = factory.on_day()
    records = factory.trio(
        amount=factory.amount(),
        booked_on=booked,
        counterparty=party.canonical,
        reference=factory.reference(),
        payable=True,
        bank_on=(date.fromisoformat(booked) + timedelta(days=gap)).isoformat(),
    )
    return CaseDraft(
        scenario_type=DATE_GAP,
        disposition="exception",
        exception_type=DATE_GAP,
        review_required=True,
        records=records,
        groups=[GroupDraft([0, 1, 2], [])],
        date_gap_days=gap,
    )


def _build_ambiguous(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    amount = factory.amount()
    shared = factory.pay_reference()
    records = [
        factory.record(SOURCE_BANK, amount, booked, party.canonical, shared, DEBIT),
        factory.record(SOURCE_LEDGER, amount, booked, party.canonical, shared, CREDIT),
        factory.record(SOURCE_INVOICE, amount, booked, party.canonical, factory.reference(), CREDIT),
        factory.record(SOURCE_INVOICE, amount, booked, party.canonical, factory.reference(), CREDIT),
    ]
    return CaseDraft(
        scenario_type=AMBIGUOUS,
        disposition="needs_review",
        exception_type=AMBIGUOUS,
        review_required=True,
        records=records,
        candidate_indexes=[0, 1, 2, 3],
    )


def _build_unmatched(factory: _Factory) -> CaseDraft:
    records = []
    names: set[str] = set()
    for source, direction in (
        (SOURCE_BANK, DEBIT),
        (SOURCE_LEDGER, CREDIT),
        (SOURCE_INVOICE, CREDIT),
    ):
        party = factory.party()
        while party.canonical in names:
            party = factory.party()
        names.add(party.canonical)
        records.append(
            factory.record(
                source,
                factory.amount(),
                factory.on_day(),
                party.canonical,
                factory.reference(),
                direction,
            )
        )
    return CaseDraft(
        scenario_type=UNMATCHED,
        disposition="exception",
        exception_type=UNMATCHED,
        review_required=False,
        records=records,
        unmatched_indexes=[0, 1, 2],
    )


def _build_conflicting(factory: _Factory) -> CaseDraft:
    party = factory.party()
    booked = factory.on_day()
    amount_a = factory.rng.randint(40, 2000) * 100
    amount_b = amount_a + factory.rng.randint(10, 90) * 100
    reference_a = factory.reference()
    reference_b = factory.reference()
    records = [
        factory.record(SOURCE_BANK, amount_a, booked, party.canonical, reference_b, DEBIT),
        factory.record(SOURCE_LEDGER, amount_a, booked, party.canonical, reference_a, CREDIT),
        factory.record(SOURCE_INVOICE, amount_a, booked, party.canonical, reference_a, CREDIT),
        factory.record(SOURCE_INVOICE, amount_b, booked, party.canonical, reference_b, CREDIT),
    ]
    return CaseDraft(
        scenario_type=CONFLICTING,
        disposition="needs_review",
        exception_type=CONFLICTING,
        review_required=True,
        records=records,
        candidate_indexes=[0, 1, 2, 3],
        discrepancy_cents=amount_b - amount_a,
    )


BUILDERS = {
    EXACT: _build_exact,
    CONSISTENT: _build_consistent,
    FUZZY_COUNTERPARTY: _build_fuzzy_counterparty,
    FUZZY_REFERENCE: _build_fuzzy_reference,
    SMALL_DATE: _build_small_date,
    SPLIT: _build_split,
    BATCH: _build_batch,
    MULTI_LEDGER: _build_multi_ledger,
    PARTIAL: _build_partial,
    SIMILAR: _build_similar,
    IDENTICAL_AMOUNTS: _build_identical_amounts,
    DUPLICATE_BANK: lambda factory: _build_duplicate(factory, DUPLICATE_BANK, SOURCE_BANK),
    DUPLICATE_LEDGER: lambda factory: _build_duplicate(factory, DUPLICATE_LEDGER, SOURCE_LEDGER),
    MISSING_BANK: lambda factory: _build_missing(factory, MISSING_BANK, SOURCE_BANK),
    MISSING_LEDGER: lambda factory: _build_missing(factory, MISSING_LEDGER, SOURCE_LEDGER),
    MISSING_INVOICE: lambda factory: _build_missing(factory, MISSING_INVOICE, SOURCE_INVOICE),
    AMOUNT_GAP: _build_amount_gap,
    DATE_GAP: _build_date_gap,
    AMBIGUOUS: _build_ambiguous,
    UNMATCHED: _build_unmatched,
    CONFLICTING: _build_conflicting,
}


def choose_scenario_types(config: dict[str, Any], rng: random.Random) -> list[str]:
    chosen: list[str] = []
    if config["cover_scenarios"]:
        chosen.extend(BUILDERS)
    remaining = config["scenario_count"] - len(chosen)
    weights = WEIGHTS[config["difficulty"]]
    bag: list[str] = []
    for name, weight in weights.items():
        bag.extend([name] * weight)
    for _ in range(max(0, remaining)):
        chosen.append(rng.choice(bag))
    return chosen


def build_dataset_documents(config: dict[str, Any]) -> dict[str, Any]:
    rng = _rng_for(config)
    factory = _Factory(rng)
    cases = [BUILDERS[name](factory) for name in choose_scenario_types(config, rng)]
    used: set[str] = set()
    for case in cases:
        for record in case.records:
            record.record_id = _new_id(rng, "rec", used)
        case.scenario_id = _new_id(rng, "scn", used)
        for group in case.groups:
            group.group_id = _new_id(rng, "grp", used)
    banks: list[RecordDraft] = []
    ledgers: list[RecordDraft] = []
    invoices: list[RecordDraft] = []
    for case in cases:
        for record in case.records:
            if record.source_type == SOURCE_BANK:
                banks.append(record)
            elif record.source_type == SOURCE_LEDGER:
                ledgers.append(record)
            else:
                invoices.append(record)
    shuffled = {
        SOURCE_BANK: fisher_yates(rng, banks),
        SOURCE_LEDGER: fisher_yates(rng, ledgers),
        SOURCE_INVOICE: fisher_yates(rng, invoices),
    }
    return _documents(config, cases, shuffled)


def _documents(config: dict[str, Any], cases: list[CaseDraft], shuffled: dict[str, list[RecordDraft]]) -> dict[str, Any]:
    inputs = {
        source: {
            "records": [record.as_dict() for record in shuffled[source]],
            "schema_version": SCHEMA_VERSION,
            "source_type": source,
        }
        for source in (SOURCE_BANK, SOURCE_LEDGER, SOURCE_INVOICE)
    }
    label_cases = [_case_document(case) for case in cases]
    label_cases.sort(key=lambda item: item["scenario_id"])
    labels = {
        "cases": label_cases,
        "date_window_days": config["date_window_days"],
        "schema_version": SCHEMA_VERSION,
        "sign_convention": SIGN_CONVENTION,
    }
    counts = {source: len(inputs[source]["records"]) for source in inputs}
    counts["total"] = sum(counts.values())
    counts["scenarios"] = len(cases)
    return {"inputs": inputs, "labels": labels, "counts": counts}


def _case_document(case: CaseDraft) -> dict[str, Any]:
    def alloc(item: AllocationDraft) -> dict[str, Any]:
        return {
            "amount_cents": item.amount_cents,
            "invoice_id": case.records[item.invoice_index].record_id,
            "record_id": case.records[item.record_index].record_id,
        }

    groups = []
    for group in case.groups:
        groups.append(
            {
                "allocations": [alloc(item) for item in group.allocations],
                "group_id": group.group_id,
                "record_ids": [case.records[index].record_id for index in group.record_indexes],
            }
        )
    return {
        "candidate_record_ids": [case.records[index].record_id for index in case.candidate_indexes],
        "counted_once_cents": case.counted_once_cents,
        "date_gap_days": case.date_gap_days,
        "discrepancy_cents": case.discrepancy_cents,
        "disposition": case.disposition,
        "duplicate_record_ids": [case.records[index].record_id for index in case.duplicate_indexes],
        "exception_type": case.exception_type,
        "groups": groups,
        "outstanding_cents": case.outstanding_cents,
        "review_required": case.review_required,
        "scenario_id": case.scenario_id,
        "scenario_type": case.scenario_type,
        "unmatched_record_ids": [case.records[index].record_id for index in case.unmatched_indexes],
    }
