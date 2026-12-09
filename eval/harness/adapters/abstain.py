"""Escalate every record. This adapter does not link records."""

from typing import Any

from eval.generator.spec import SOURCE_BANK, SOURCE_INVOICE, SOURCE_LEDGER
from eval.harness.adapters.base import AdapterRequest, escalation, run_processing

ADAPTER_NAME = "abstain"
ADAPTER_VERSION = "1.0.0"


class AbstainAdapter:
    name = ADAPTER_NAME
    version = ADAPTER_VERSION

    def reconcile(self, request: AdapterRequest) -> dict[str, Any]:
        records = []
        for source in (SOURCE_BANK, SOURCE_LEDGER, SOURCE_INVOICE):
            records.extend(request.records[source])
        records.sort(key=lambda record: record["record_id"])
        predictions = [
            escalation(record["record_id"], f"prd-abstain-{index:06d}", "abstain")
            for index, record in enumerate(records, start=1)
        ]
        return {
            "adapter": {"name": self.name, "role": "reference", "version": self.version},
            "predictions": predictions,
            "processing": run_processing("abstain"),
            "schema_version": 1,
        }
