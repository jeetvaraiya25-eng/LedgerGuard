"""Deterministic JSON and raw-row hashes. No clocks and no randomness."""

import hashlib
import json
from typing import Any

from eval.generator.spec import HASH_FIELDS


def canonical_bytes(payload: Any) -> bytes:
    """Encode JSON with sorted keys and a trailing newline."""
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True)
    return (text + "\n").encode("utf-8")


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def raw_row_hash(record: dict[str, Any]) -> str:
    """Hash the financial fields. The opaque id is not part of the raw row."""
    body = {field: record[field] for field in HASH_FIELDS}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def fisher_yates(rng: Any, items: list[Any]) -> list[Any]:
    """Shuffle with randrange so the order does not depend on Random.shuffle."""
    copied = list(items)
    for index in range(len(copied) - 1, 0, -1):
        swap = rng.randrange(index + 1)
        copied[index], copied[swap] = copied[swap], copied[index]
    return copied
