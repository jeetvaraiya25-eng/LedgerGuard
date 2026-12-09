"""Load public inputs without opening the label directory."""

import json
from pathlib import Path
from typing import Any

from eval.generator.codec import sha256_bytes
from eval.generator.spec import INPUT_FILES, INPUT_MANIFEST, SOURCE_BANK, SOURCE_INVOICE, SOURCE_LEDGER
from eval.harness.adapters.base import AdapterRequest


def load_adapter_request(dataset_dir: Path) -> AdapterRequest:
    """Read bank, ledger, invoice, and the input manifest. Labels stay unread."""
    root = Path(dataset_dir)
    records = {
        SOURCE_BANK: _read_records(root / INPUT_FILES[SOURCE_BANK]),
        SOURCE_LEDGER: _read_records(root / INPUT_FILES[SOURCE_LEDGER]),
        SOURCE_INVOICE: _read_records(root / INPUT_FILES[SOURCE_INVOICE]),
    }
    manifest = json.loads((root / INPUT_MANIFEST).read_text(encoding="utf-8"))
    return AdapterRequest(records=records, manifest=manifest)


def dataset_identity(dataset_dir: Path) -> dict[str, Any]:
    root = Path(dataset_dir)
    manifest_bytes = (root / INPUT_MANIFEST).read_bytes()
    manifest = json.loads(manifest_bytes)
    return {
        "configuration": manifest.get("configuration"),
        "counts": manifest.get("counts"),
        "generator_version": manifest.get("generator_version"),
        "input_manifest_sha256": sha256_bytes(manifest_bytes),
        "schema_version": manifest.get("schema_version"),
        "seed": manifest.get("seed"),
    }


def _read_records(path: Path) -> list[dict[str, Any]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    records = document.get("records")
    if not isinstance(records, list):
        raise ValueError(f"{path.name} has no record list.")
    return records
