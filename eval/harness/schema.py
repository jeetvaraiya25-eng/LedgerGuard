"""Validate a prediction document before any score is computed."""

from typing import Any

from eval.generator.spec import SCENARIO_TYPES
from eval.harness.spec import (
    DISPOSITIONS,
    EVIDENCE_FIELDS,
    LIFECYCLES,
    MODES,
    PREDICTION_SCHEMA_VERSION,
    PROCESSING_STATUSES,
    ROLES,
)


class PredictionError(ValueError):
    """The prediction file cannot be graded. The message lists the failures."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


def validate_predictions(document: Any, known_ids: set[str], record_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(document, dict):
        raise PredictionError(["Prediction document is not an object."])
    if document.get("schema_version") != PREDICTION_SCHEMA_VERSION:
        errors.append("Prediction schema_version is not supported.")
    adapter = document.get("adapter")
    if not isinstance(adapter, dict) or not adapter.get("name") or not adapter.get("version"):
        errors.append("Prediction adapter name and version are required.")
    elif adapter.get("role") not in ROLES:
        errors.append("Prediction adapter role is not recognized.")
    processing = document.get("processing")
    if not isinstance(processing, dict):
        errors.append("Prediction processing block is required.")
    else:
        _check_run_processing(processing, errors)
    predictions = document.get("predictions")
    if not isinstance(predictions, list):
        errors.append("Prediction list is required.")
        predictions = []
    seen: set[str] = set()
    for index, prediction in enumerate(predictions):
        _check_prediction(index, prediction, known_ids, record_by_id, seen, errors)
    if errors:
        raise PredictionError(errors)
    return document


def _check_run_processing(processing: dict[str, Any], errors: list[str]) -> None:
    if processing.get("mode") not in MODES:
        errors.append("Run processing mode is not recognized.")
    if processing.get("status") not in PROCESSING_STATUSES:
        errors.append("Run processing status is not recognized.")
    _optional_number(processing.get("duration_ms"), "Run duration_ms", errors, minimum=0)
    for name in ("retries", "timeouts", "fallbacks", "failed_count"):
        _optional_int(processing.get(name), name, errors)
    model = processing.get("model", None)
    if model is None:
        return
    if not isinstance(model, dict) or not isinstance(model.get("calls"), int) or isinstance(model.get("calls"), bool):
        errors.append("Model usage needs an integer call count when a model block is present.")
        return
    if model.get("calls") < 0:
        errors.append("Model call count cannot be negative.")
    if "cost_known" not in model or not isinstance(model.get("cost_known"), bool):
        errors.append("Model cost_known must be true or false. An unknown cost is not zero.")
    if model.get("cost_known") and not isinstance(model.get("cost"), (int, float)):
        errors.append("A known model cost must be a number.")
    if model.get("cost_known") is False and model.get("cost") not in (None,):
        errors.append("An unknown model cost must be null, not a number.")


def _check_prediction(
    index: int,
    prediction: Any,
    known_ids: set[str],
    record_by_id: dict[str, dict[str, Any]],
    seen: set[str],
    errors: list[str],
) -> None:
    prefix = f"Prediction {index}"
    if not isinstance(prediction, dict):
        errors.append(f"{prefix} is not an object.")
        return
    prediction_id = prediction.get("prediction_id")
    if not isinstance(prediction_id, str) or not prediction_id.startswith("prd-"):
        errors.append(f"{prefix} id must start with prd-.")
    elif prediction_id in seen:
        errors.append(f"{prediction_id} is duplicated.")
    else:
        seen.add(prediction_id)
    record_ids = prediction.get("record_ids")
    if not isinstance(record_ids, list) or not record_ids or len(record_ids) != len(set(record_ids)):
        errors.append(f"{prefix} record_ids must be a non-empty list of unique ids.")
        record_ids = []
    _require_known(prefix, record_ids, known_ids, errors)
    if prediction.get("disposition") not in DISPOSITIONS:
        errors.append(f"{prefix} disposition is not recognized.")
    if prediction.get("lifecycle") not in LIFECYCLES:
        errors.append(f"{prefix} lifecycle is not recognized.")
    if not isinstance(prediction.get("auto_resolved"), bool) or not isinstance(prediction.get("review_required"), bool):
        errors.append(f"{prefix} auto_resolved and review_required must be booleans.")
    else:
        _check_resolution_flags(prefix, prediction, errors)
    _check_groups(prefix, prediction, set(record_ids), known_ids, record_by_id, errors)
    for name in ("outstanding_cents", "discrepancy_cents", "counted_once_cents"):
        value = prediction.get(name)
        if type(value) is not int or value < 0:
            errors.append(f"{prefix} {name} must be a non-negative integer.")
    exception_type = prediction.get("exception_type")
    if exception_type is not None and exception_type not in SCENARIO_TYPES and exception_type != "failed":
        errors.append(f"{prefix} exception_type is not recognized.")
    confidence = prediction.get("confidence")
    if confidence is not None and (
        isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= float(confidence) <= 1
    ):
        errors.append(f"{prefix} confidence must be null or a number from 0 to 1.")
    for bucket in ("duplicate_record_ids", "candidate_record_ids", "unmatched_record_ids"):
        values = prediction.get(bucket)
        if not isinstance(values, list):
            errors.append(f"{prefix} {bucket} must be a list.")
            continue
        _require_known(prefix, values, known_ids, errors)
        if any(record_id not in record_ids for record_id in values):
            errors.append(f"{prefix} {bucket} cites a record outside record_ids.")
    evidence = prediction.get("evidence")
    if not isinstance(evidence, list):
        errors.append(f"{prefix} evidence must be a list.")
    else:
        for entry in evidence:
            _check_evidence(prefix, entry, known_ids, errors)
    if prediction.get("explanation") is not None and not isinstance(prediction.get("explanation"), str):
        errors.append(f"{prefix} explanation must be a string or null.")
    item_processing = prediction.get("processing")
    if not isinstance(item_processing, dict):
        errors.append(f"{prefix} processing block is required.")
    else:
        if item_processing.get("mode") not in MODES:
            errors.append(f"{prefix} processing mode is not recognized.")
        if item_processing.get("status") not in PROCESSING_STATUSES:
            errors.append(f"{prefix} processing status is not recognized.")
        _optional_number(item_processing.get("duration_ms"), f"{prefix} duration_ms", errors, minimum=0)


def _check_resolution_flags(prefix: str, prediction: dict[str, Any], errors: list[str]) -> None:
    if prediction["auto_resolved"] and prediction["review_required"]:
        errors.append(f"{prefix} cannot auto-resolve and require review.")
    if prediction["auto_resolved"] and (
        prediction.get("lifecycle") != "resolved" or prediction.get("disposition") == "failed"
    ):
        errors.append(f"{prefix} auto-resolution requires lifecycle resolved and a non-failed disposition.")
    if prediction.get("lifecycle") == "escalated" and not prediction["review_required"]:
        errors.append(f"{prefix} escalation requires review_required.")
    if prediction.get("disposition") == "failed" and prediction.get("lifecycle") != "failed":
        errors.append(f"{prefix} a failed disposition requires a failed lifecycle.")


def _check_groups(
    prefix: str,
    prediction: dict[str, Any],
    record_ids: set[str],
    known_ids: set[str],
    record_by_id: dict[str, dict[str, Any]],
    errors: list[str],
) -> None:
    groups = prediction.get("groups")
    if not isinstance(groups, list):
        errors.append(f"{prefix} groups must be a list.")
        return
    for group in groups:
        if not isinstance(group, dict):
            errors.append(f"{prefix} group is not an object.")
            continue
        members = group.get("record_ids")
        if not isinstance(members, list) or len(members) != len(set(members)):
            errors.append(f"{prefix} group record_ids must be unique.")
            members = []
        if any(record_id not in record_ids for record_id in members):
            errors.append(f"{prefix} group cites a record outside the prediction.")
        member_set = set(members)
        allocations = group.get("allocations")
        if not isinstance(allocations, list):
            errors.append(f"{prefix} allocations must be a list.")
            continue
        for allocation in allocations:
            if not isinstance(allocation, dict):
                errors.append(f"{prefix} allocation is not an object.")
                continue
            record_id = allocation.get("record_id")
            invoice_id = allocation.get("invoice_id")
            amount = allocation.get("amount_cents")
            if record_id not in member_set or invoice_id not in member_set:
                errors.append(f"{prefix} allocation cites a record outside its group.")
            if record_id not in known_ids or invoice_id not in known_ids:
                errors.append(f"{prefix} allocation cites an unknown record.")
                continue
            if type(amount) is not int or amount <= 0:
                errors.append(f"{prefix} allocation amount must be a positive integer number of cents.")
            elif record_by_id[invoice_id]["source_type"] != "invoice":
                errors.append(f"{prefix} allocation invoice_id is not an invoice.")


def _check_evidence(prefix: str, entry: Any, known_ids: set[str], errors: list[str]) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{prefix} evidence entry is not an object.")
        return
    if entry.get("kind") == "allocation":
        if entry.get("record_id") not in known_ids or entry.get("invoice_id") not in known_ids:
            errors.append(f"{prefix} allocation evidence cites an unknown record.")
        if type(entry.get("amount_cents")) is not int or entry.get("amount_cents") <= 0:
            errors.append(f"{prefix} allocation evidence amount must be a positive integer.")
        return
    if entry.get("record_id") not in known_ids:
        errors.append(f"{prefix} evidence cites an unknown record.")
    if entry.get("field") not in EVIDENCE_FIELDS:
        errors.append(f"{prefix} evidence field is not a source field.")


def _require_known(prefix: str, record_ids: list[Any], known_ids: set[str], errors: list[str]) -> None:
    unknown = [record_id for record_id in record_ids if record_id not in known_ids]
    if unknown:
        errors.append(f"{prefix} cites unknown records: {', '.join(str(record_id) for record_id in unknown)}.")


def _optional_int(value: Any, name: str, errors: list[str]) -> None:
    if value is None:
        return
    if type(value) is not int or value < 0:
        errors.append(f"{name} must be a non-negative integer or null.")


def _optional_number(value: Any, name: str, errors: list[str], minimum: float) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < minimum:
        errors.append(f"{name} must be a non-negative number or null.")
