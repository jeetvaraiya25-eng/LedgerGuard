"""Scenario catalog, difficulty weights, and dataset size targets.

Weights change which situations appear. They are not a record-count dial.
"""

GENERATOR_VERSION = "1.0.0"
SCHEMA_VERSION = 1
DATE_WINDOW_DAYS = 5
DATE_ORIGIN_ISO = "2026-01-06"
CURRENCY = "USD"
CURRENCIES = (CURRENCY,)
SIGN_CONVENTION = "cash-v1"

SOURCE_BANK = "bank_statement"
SOURCE_LEDGER = "ledger"
SOURCE_INVOICE = "invoice"
SOURCES = (SOURCE_BANK, SOURCE_LEDGER, SOURCE_INVOICE)

DEBIT = "debit"
CREDIT = "credit"
DIRECTIONS = (DEBIT, CREDIT)

DISPOSITION_MATCHED = "matched"
DISPOSITION_EXCEPTION = "exception"
DISPOSITION_REVIEW = "needs_review"
DISPOSITIONS = (DISPOSITION_MATCHED, DISPOSITION_EXCEPTION, DISPOSITION_REVIEW)

EXACT = "exact_one_to_one"
FUZZY_COUNTERPARTY = "fuzzy_counterparty"
FUZZY_REFERENCE = "fuzzy_reference"
SMALL_DATE = "small_date_difference"
CONSISTENT = "consistent_trio"
SPLIT = "split_payment"
BATCH = "batched_payment"
MULTI_LEDGER = "multiple_ledger_entries"
PARTIAL = "partial_payment"
SIMILAR = "similar_counterparty"
IDENTICAL_AMOUNTS = "identical_amounts"
DUPLICATE_BANK = "duplicate_bank"
DUPLICATE_LEDGER = "duplicate_ledger"
MISSING_BANK = "missing_bank"
MISSING_LEDGER = "missing_ledger"
MISSING_INVOICE = "missing_invoice"
AMOUNT_GAP = "amount_discrepancy"
DATE_GAP = "date_discrepancy"
AMBIGUOUS = "ambiguous"
UNMATCHED = "unmatched"
CONFLICTING = "conflicting_evidence"

SCENARIO_TYPES = (
    EXACT,
    FUZZY_COUNTERPARTY,
    FUZZY_REFERENCE,
    SMALL_DATE,
    CONSISTENT,
    SPLIT,
    BATCH,
    MULTI_LEDGER,
    PARTIAL,
    SIMILAR,
    IDENTICAL_AMOUNTS,
    DUPLICATE_BANK,
    DUPLICATE_LEDGER,
    MISSING_BANK,
    MISSING_LEDGER,
    MISSING_INVOICE,
    AMOUNT_GAP,
    DATE_GAP,
    AMBIGUOUS,
    UNMATCHED,
    CONFLICTING,
)

# Fixed expansion size for each scenario. Generation reports the resulting total.
RECORD_COUNTS = {
    EXACT: 3,
    FUZZY_COUNTERPARTY: 3,
    FUZZY_REFERENCE: 3,
    SMALL_DATE: 3,
    CONSISTENT: 3,
    SPLIT: 7,
    BATCH: 5,
    MULTI_LEDGER: 5,
    PARTIAL: 3,
    SIMILAR: 6,
    IDENTICAL_AMOUNTS: 9,
    DUPLICATE_BANK: 4,
    DUPLICATE_LEDGER: 4,
    MISSING_BANK: 2,
    MISSING_LEDGER: 2,
    MISSING_INVOICE: 2,
    AMOUNT_GAP: 3,
    DATE_GAP: 3,
    AMBIGUOUS: 4,
    UNMATCHED: 3,
    CONFLICTING: 4,
}

EASY_WEIGHTS = {
    EXACT: 42,
    CONSISTENT: 28,
    SMALL_DATE: 14,
    FUZZY_REFERENCE: 9,
    FUZZY_COUNTERPARTY: 7,
}

MEDIUM_WEIGHTS = {
    EXACT: 16,
    CONSISTENT: 10,
    FUZZY_COUNTERPARTY: 10,
    FUZZY_REFERENCE: 10,
    SMALL_DATE: 10,
    SPLIT: 8,
    BATCH: 8,
    MULTI_LEDGER: 6,
    DUPLICATE_BANK: 5,
    DUPLICATE_LEDGER: 5,
    MISSING_BANK: 4,
    MISSING_LEDGER: 4,
    MISSING_INVOICE: 4,
}

HARD_WEIGHTS = {
    EXACT: 9,
    CONSISTENT: 6,
    FUZZY_COUNTERPARTY: 6,
    FUZZY_REFERENCE: 6,
    SMALL_DATE: 5,
    SPLIT: 6,
    BATCH: 6,
    MULTI_LEDGER: 4,
    PARTIAL: 6,
    SIMILAR: 5,
    IDENTICAL_AMOUNTS: 5,
    DUPLICATE_BANK: 3,
    DUPLICATE_LEDGER: 3,
    MISSING_BANK: 2,
    MISSING_LEDGER: 2,
    MISSING_INVOICE: 2,
    AMOUNT_GAP: 4,
    DATE_GAP: 4,
    AMBIGUOUS: 6,
    UNMATCHED: 4,
    CONFLICTING: 6,
}

WEIGHTS = {
    "easy": EASY_WEIGHTS,
    "medium": MEDIUM_WEIGHTS,
    "hard": HARD_WEIGHTS,
}

PRESET_TARGETS = {
    "small": 100,
    "medium": 1_000,
    "large": 10_000,
}

HASH_FIELDS = (
    "source_type",
    "amount_cents",
    "currency",
    "booked_on",
    "counterparty",
    "reference",
    "description",
    "direction",
    "account_id",
)

INPUT_FILES = {
    SOURCE_BANK: "inputs/bank.json",
    SOURCE_LEDGER: "inputs/ledger.json",
    SOURCE_INVOICE: "inputs/invoices.json",
}
INPUT_MANIFEST = "inputs/manifest.json"
LABEL_FILE = "labels/labels.json"
LABEL_MANIFEST = "labels/manifest.json"
ALLOWED_FILES = frozenset({*INPUT_FILES.values(), INPUT_MANIFEST, LABEL_FILE, LABEL_MANIFEST})

LEAK_TOKENS = (
    *SCENARIO_TYPES,
    "needs_review",
    "ground_truth",
    "exception_type",
    "scenario_id",
    "scn-",
    "grp-",
    "candidate_record_ids",
    "counted_once_cents",
)
