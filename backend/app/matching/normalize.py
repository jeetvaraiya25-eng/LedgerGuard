"""Deterministic text normalization. The original strings stay on the record.

Normalization collisions are real: "Acme Co" and "Acme Company" both become "ACME",
and "INV-10001", "INV 10001", and "INV10001" become "INV10001". Equal normalized
text is not identity. A match still needs amount, currency, direction, and a
unique candidate.
"""

import re

_SUFFIXES = frozenset({"LLC", "INC", "LTD", "CO", "COMPANY", "CORP", "CORPORATION"})


def normalize_counterparty(value: str) -> str:
    text = value.upper()
    text = re.sub(r"[^A-Z0-9]+", " ", text)
    parts = [part for part in text.split() if part]
    while parts and parts[-1] in _SUFFIXES:
        parts.pop()
    return " ".join(parts)


def normalize_reference(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())
