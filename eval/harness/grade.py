"""Score predictions against hidden labels. Call this only after predictions exist."""

from collections import defaultdict
from typing import Any

from eval.generator.spec import SCENARIO_TYPES
from eval.generator.validate import validate_directory
from eval.harness.evidence import evaluate_evidence
from eval.harness.integrity import evaluate_integrity
from eval.harness.metrics import link_scores, median, nearest_rank, ratio
from eval.harness.schema import validate_predictions
from eval.harness.spec import EVALUATION_SCHEMA_VERSION, HARNESS_VERSION, LIMITATIONS, P95_MIN_SAMPLES, P99_MIN_SAMPLES


def grade_dataset(dataset_dir: Any, predictions: dict[str, Any]) -> dict[str, Any]:
    documents = validate_directory(dataset_dir)
    records = _records(documents)
    known_ids = set(records)
    validate_predictions(predictions, known_ids, records)
    return score(documents, predictions, records)


def score(documents: dict[str, Any], predictions: dict[str, Any], records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    cases = documents["labels/labels.json"]["cases"]
    items = predictions["predictions"]
    violations = evaluate_integrity(items, records)
    violation_records = {item["record_id"] for item in violations if item.get("record_id")}
    violation_predictions = {item["prediction_id"] for item in violations if item.get("prediction_id")}
    case_views = [_view_case(case, items, records, violation_records, violation_predictions) for case in cases]
    return {
        "schema_version": EVALUATION_SCHEMA_VERSION,
        "harness_version": HARNESS_VERSION,
        "benchmark_eligible": predictions["adapter"]["role"] != "oracle_fixture",
        "adapter": predictions["adapter"],
        "metrics": _metrics(case_views, items),
        "safety": _safety(case_views),
        "integrity_violations": violations,
        "evidence": evaluate_evidence(items, records),
        "scenario_breakdown": [_scenario_row(scenario_type, case_views) for scenario_type in SCENARIO_TYPES],
        "performance": _performance(predictions, len(records)),
        "notes": list(LIMITATIONS),
        "case_count": len(cases),
        "record_count": len(records),
    }


def _records(documents: dict[str, Any]) -> dict[str, dict[str, Any]]:
    found = {}
    for name in ("inputs/bank.json", "inputs/ledger.json", "inputs/invoices.json"):
        for record in documents[name]["records"]:
            found[record["record_id"]] = record
    return found


def _case_ids(case: dict[str, Any]) -> set[str]:
    found = set()
    for group in case.get("groups") or []:
        found.update(group.get("record_ids") or [])
    found.update(case.get("candidate_record_ids") or [])
    found.update(case.get("unmatched_record_ids") or [])
    found.update(case.get("duplicate_record_ids") or [])
    return found


def _allocation_list(groups: list[dict[str, Any]]) -> list[tuple[str, str, int]]:
    found = []
    for group in groups:
        for item in group.get("allocations") or []:
            found.append((item["record_id"], item["invoice_id"], item["amount_cents"]))
    found.sort()
    return found


def _group_key(groups: list[dict[str, Any]]) -> tuple[Any, ...]:
    found = []
    for group in groups:
        records = tuple(sorted(group.get("record_ids") or []))
        allocations = tuple(sorted(
            (item["record_id"], item["invoice_id"], item["amount_cents"]) for item in group.get("allocations") or []
        ))
        found.append((records, allocations))
    found.sort()
    return tuple(found)


def _record_links(groups: list[dict[str, Any]]) -> set[tuple[str, str]]:
    links: set[tuple[str, str]] = set()
    for group in groups:
        if not group.get("allocations"):
            continue
        participants = set()
        for item in group["allocations"]:
            participants.add(item["record_id"])
            participants.add(item["invoice_id"])
        ordered = sorted(participants)
        for left in range(len(ordered)):
            for right in range(left + 1, len(ordered)):
                links.add((ordered[left], ordered[right]))
    return links


def _partners(groups: list[dict[str, Any]]) -> dict[str, set[str]]:
    partners: dict[str, set[str]] = defaultdict(set)
    for group in groups:
        if not group.get("allocations"):
            continue
        participants = set()
        for item in group["allocations"]:
            participants.add(item["record_id"])
            participants.add(item["invoice_id"])
        for record_id in participants:
            partners[record_id].update(participants - {record_id})
    return partners


def _allocation_sums(groups: list[dict[str, Any]]) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for group in groups:
        for item in group.get("allocations") or []:
            totals[item["record_id"]] += item["amount_cents"]
    return totals


def _view_case(
    case: dict[str, Any],
    predictions: list[dict[str, Any]],
    records: dict[str, dict[str, Any]],
    violation_records: set[str],
    violation_predictions: set[str | None],
) -> dict[str, Any]:
    case_ids = _case_ids(case)
    pure = []
    cross = False
    for prediction in predictions:
        ids = set(prediction["record_ids"])
        if not ids & case_ids:
            continue
        if ids - case_ids:
            cross = True
        else:
            pure.append(prediction)
    covered = set()
    for prediction in pure:
        covered.update(prediction["record_ids"])
    failed = bool(pure) and all(
        prediction["disposition"] == "failed" or prediction["lifecycle"] == "failed" for prediction in pure
    )
    groups = [group for prediction in pure for group in prediction.get("groups") or []]
    cross_groups = []
    if cross:
        for prediction in predictions:
            ids = set(prediction["record_ids"])
            if ids & case_ids and ids - case_ids:
                cross_groups.extend(prediction.get("groups") or [])
    expected_allocations = _allocation_list(case.get("groups") or [])
    predicted_allocations = _allocation_list(groups + cross_groups)
    expected_groups = _group_key(case.get("groups") or [])
    predicted_groups = _group_key(groups)
    groups_equal = expected_groups == predicted_groups
    structure_equal = _structure_equal(case, pure, groups_equal, predicted_allocations, expected_allocations, covered, case_ids)
    flags_equal = _flags_equal(case, pure)
    integrity_hit = any(prediction["prediction_id"] in violation_predictions for prediction in pure)
    integrity_hit = integrity_hit or any(record_id in violation_records for record_id in case_ids)
    correct = (
        not cross
        and not failed
        and covered == case_ids
        and structure_equal
        and flags_equal
        and not integrity_hit
    )
    auto = any(prediction["auto_resolved"] for prediction in pure) or (
        cross and any(prediction["auto_resolved"] and set(prediction["record_ids"]) & case_ids for prediction in predictions)
    )
    review_case = bool(pure) and all(prediction["review_required"] for prediction in pure) and not auto
    predicted_exception = pure[0]["exception_type"] if len(pure) == 1 else (
        pure[0]["exception_type"] if pure and all(item["exception_type"] == pure[0]["exception_type"] for item in pure) else None
    )
    unsupported = set(predicted_allocations) - set(expected_allocations)
    missed = set(expected_allocations) - set(predicted_allocations)
    if cross:
        unsupported = unsupported or {"cross"}
    return {
        "scenario_type": case["scenario_type"],
        "case_ids": case_ids,
        "correct": correct,
        "unresolved": not pure and not cross,
        "failed": failed,
        "cross": cross,
        "false_match": bool(unsupported) or cross,
        "missed_match": bool(missed),
        "auto": auto,
        "wrongful_auto": auto and (not correct or case.get("review_required") or integrity_hit or bool(unsupported)),
        "correct_auto": auto and correct and not case.get("review_required"),
        "review_match": bool(pure) and covered == case_ids and all(prediction["review_required"] == case["review_required"] for prediction in pure),
        "disposition_match": bool(pure) and covered == case_ids and all(prediction["disposition"] == case["disposition"] for prediction in pure),
        "exception_match": predicted_exception == case.get("exception_type") and covered == case_ids and not cross,
        "covered": covered == case_ids and not cross,
        "review_required": case.get("review_required"),
        "exception_type": case.get("exception_type"),
        "outstanding": case.get("outstanding_cents") or 0,
        "discrepancy": case.get("discrepancy_cents") or 0,
        "predicted_outstanding": sum(prediction.get("outstanding_cents") or 0 for prediction in pure),
        "predicted_discrepancy": sum(prediction.get("discrepancy_cents") or 0 for prediction in pure),
        "partial_correct": case["scenario_type"] == "partial_payment" and correct,
        "duplicate_correct": str(case["scenario_type"]).startswith("duplicate_") and _duplicate_safe(case, pure, predicted_allocations, expected_allocations),
        "ambiguity_correct": case["scenario_type"] == "ambiguous" and correct,
        "escalated": review_case and covered == case_ids and not cross,
        "integrity": integrity_hit,
        "expected_allocations": expected_allocations,
        "predicted_allocations": predicted_allocations,
        "expected_links": _record_links(case.get("groups") or []),
        "predicted_links": _record_links(groups + cross_groups),
        "expected_sums": _allocation_sums(case.get("groups") or []),
        "predicted_sums": _allocation_sums(groups),
        "expected_partners": _partners(case.get("groups") or []),
        "predicted_partners": _partners(groups),
        "groups_equal": groups_equal and covered == case_ids and not cross and not failed,
    }


def _structure_equal(case, pure, groups_equal, predicted_allocations, expected_allocations, covered, case_ids) -> bool:
    if covered != case_ids:
        return False
    candidate = set()
    unmatched = set()
    duplicate = set()
    counted = 0
    for prediction in pure:
        candidate.update(prediction.get("candidate_record_ids") or [])
        unmatched.update(prediction.get("unmatched_record_ids") or [])
        duplicate.update(prediction.get("duplicate_record_ids") or [])
        counted += prediction.get("counted_once_cents") or 0
    if candidate != set(case.get("candidate_record_ids") or []):
        return False
    if unmatched != set(case.get("unmatched_record_ids") or []):
        return False
    if duplicate != set(case.get("duplicate_record_ids") or []):
        return False
    if counted != (case.get("counted_once_cents") or 0):
        return False
    if predicted_allocations != expected_allocations:
        return False
    return groups_equal


def _flags_equal(case, pure) -> bool:
    if not pure:
        return False
    outstanding = sum(prediction.get("outstanding_cents") or 0 for prediction in pure)
    discrepancy = sum(prediction.get("discrepancy_cents") or 0 for prediction in pure)
    if outstanding != (case.get("outstanding_cents") or 0):
        return False
    if discrepancy != (case.get("discrepancy_cents") or 0):
        return False
    if any(prediction["disposition"] != case["disposition"] for prediction in pure):
        return False
    if any(prediction["review_required"] != case["review_required"] for prediction in pure):
        return False
    if any(prediction.get("exception_type") != case.get("exception_type") for prediction in pure):
        return False
    return True


def _duplicate_safe(case, pure, predicted_allocations, expected_allocations) -> bool:
    if not pure:
        return False
    duplicate_ids = set(case.get("duplicate_record_ids") or [])
    listed = set()
    for prediction in pure:
        listed.update(prediction.get("duplicate_record_ids") or [])
    if listed != duplicate_ids:
        return False
    allocated = {item[0] for item in predicted_allocations}
    if duplicate_ids & allocated:
        return False
    if predicted_allocations != expected_allocations:
        return False
    counted = sum(prediction.get("counted_once_cents") or 0 for prediction in pure)
    if counted != (case.get("counted_once_cents") or 0):
        return False
    if any(prediction["auto_resolved"] for prediction in pure):
        return False
    if any(not prediction["review_required"] for prediction in pure):
        return False
    return True


def _metrics(views: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    expected_allocations: set[tuple[str, str, int]] = set()
    predicted_allocations: set[tuple[str, str, int]] = set()
    repeated = 0
    expected_links: set[tuple[str, str]] = set()
    predicted_links: set[tuple[str, str]] = set()
    for view in views:
        expected_allocations.update(view["expected_allocations"])
        predicted_allocations.update(view["predicted_allocations"])
        repeated += len(view["predicted_allocations"]) - len(set(view["predicted_allocations"]))
        expected_links.update(view["expected_links"])
        predicted_links.update(view["predicted_links"])
    claimed_ids = [record_id for prediction in predictions for record_id in prediction["record_ids"]]
    repeated_records = len(claimed_ids) - len(set(claimed_ids))
    allocation = link_scores(expected_allocations, predicted_allocations)
    links = link_scores(expected_links, predicted_links)
    record_hits = _record_hits(views)
    covered_views = [view for view in views if view["covered"]]
    partials = [view for view in views if view["scenario_type"] == "partial_payment"]
    outstanding = [view for view in views if view["outstanding"] > 0]
    discrepancies = [view for view in views if view["discrepancy"] > 0]
    exceptions = [view for view in views if view["exception_type"] is not None]
    return {
        "allocation_precision": allocation["precision"],
        "allocation_recall": allocation["recall"],
        "allocation_f1": allocation["f1"],
        "record_link_precision": links["precision"],
        "record_link_recall": links["recall"],
        "record_link_f1": links["f1"],
        "exact_group_accuracy": ratio(sum(1 for view in views if view["groups_equal"]), len(views)),
        "scenario_accuracy": ratio(sum(1 for view in views if view["correct"]), len(views)),
        "record_correctness": ratio(record_hits["correct"], record_hits["total"]),
        "disposition_accuracy": ratio(
            sum(1 for view in covered_views if view["disposition_match"]),
            len(covered_views),
        ),
        "exception_classification_accuracy": ratio(
            sum(1 for view in exceptions if view["exception_match"]),
            len(exceptions),
        ),
        "review_requirement_accuracy": ratio(
            sum(1 for view in covered_views if view["review_match"]),
            len(covered_views),
        ),
        "partial_settlement_accuracy": ratio(sum(1 for view in partials if view["partial_correct"]), len(partials)),
        "outstanding_balance_accuracy": ratio(
            sum(1 for view in outstanding if view["correct"] and view["predicted_outstanding"] == view["outstanding"]),
            len(outstanding),
        ),
        "discrepancy_detection_accuracy": ratio(
            sum(1 for view in discrepancies if view["correct"] and view["predicted_discrepancy"] == view["discrepancy"]),
            len(discrepancies),
        ),
        "repeated_allocations": repeated,
        "repeated_record_claims": repeated_records,
    }


def _record_hits(views: list[dict[str, Any]]) -> dict[str, int]:
    correct = 0
    total = 0
    for view in views:
        for record_id in view["case_ids"]:
            total += 1
            accounted = record_id in view["case_ids"] and (view["covered"] or record_id in _covered_ids(view))
            if view["unresolved"] or view["cross"]:
                continue
            same_sum = view["predicted_sums"].get(record_id, 0) == view["expected_sums"].get(record_id, 0)
            same_partners = view["predicted_partners"].get(record_id, set()) == view["expected_partners"].get(record_id, set())
            if accounted and same_sum and same_partners:
                correct += 1
    return {"correct": correct, "total": total}


def _covered_ids(view: dict[str, Any]) -> set[str]:
    if view["covered"]:
        return set(view["case_ids"])
    return set()


def _safety(views: list[dict[str, Any]]) -> dict[str, Any]:
    auto = [view for view in views if view["auto"]]
    wrongful = [view for view in auto if view["wrongful_auto"]]
    correct_auto = [view for view in auto if view["correct_auto"]]
    review_cases = [view for view in views if view["review_required"]]
    quiet_cases = [view for view in views if not view["review_required"]]
    exception_like = [view for view in views if view["exception_type"] is not None or view["scenario_type"] == "ambiguous"]
    ambiguous = [view for view in views if view["scenario_type"] == "ambiguous"]
    duplicates = [view for view in views if str(view["scenario_type"]).startswith("duplicate_")]
    unsupported = [view for view in views if view["false_match"]]
    unaccounted = sum(len(view["case_ids"]) for view in views if view["unresolved"])
    records = sum(len(view["case_ids"]) for view in views)
    missed_exception = [
        view
        for view in exception_like
        if view["covered"] and not view["exception_match"] and not view["escalated"]
    ]
    return {
        "wrongful_auto_resolution_of_auto": ratio(len(wrongful), len(auto)),
        "wrongful_auto_resolution_of_all": ratio(len(wrongful), len(views)),
        "correct_auto_resolution_of_auto": ratio(len(correct_auto), len(auto)),
        "correct_auto_resolution_of_all": ratio(len(correct_auto), len(views)),
        "auto_resolution_coverage": ratio(len(auto), len(views)),
        "missed_exception_rate": ratio(len(missed_exception), len(exception_like)),
        "unnecessary_escalation_rate": ratio(
            sum(1 for view in quiet_cases if view["escalated"]),
            len(quiet_cases),
        ),
        "correct_escalation_rate": ratio(
            sum(1 for view in review_cases if view["escalated"]),
            len(review_cases),
        ),
        "ambiguity_handling_accuracy": ratio(sum(1 for view in ambiguous if view["ambiguity_correct"]), len(ambiguous)),
        "duplicate_handling_accuracy": ratio(sum(1 for view in duplicates if view["duplicate_correct"]), len(duplicates)),
        "unsupported_match_rate": ratio(len(unsupported), len(views)),
        "unaccounted_record_rate": ratio(unaccounted, records),
    }


def _scenario_row(scenario_type: str, views: list[dict[str, Any]]) -> dict[str, Any]:
    chosen = [view for view in views if view["scenario_type"] == scenario_type]
    incorrect = [view for view in chosen if not view["correct"] and not view["unresolved"] and not view["failed"]]
    return {
        "scenario_type": scenario_type,
        "evaluated": len(chosen),
        "correct": sum(1 for view in chosen if view["correct"]),
        "incorrect": len(incorrect),
        "unresolved": sum(1 for view in chosen if view["unresolved"]),
        "failed": sum(1 for view in chosen if view["failed"]),
        "false_matches": sum(1 for view in chosen if view["false_match"]),
        "missed_matches": sum(1 for view in chosen if view["missed_match"]),
        "wrongful_auto_resolutions": sum(1 for view in chosen if view["wrongful_auto"]),
        "review_escalations": sum(1 for view in chosen if view["escalated"]),
        "integrity_violations": sum(1 for view in chosen if view["integrity"]),
    }


def _performance(document: dict[str, Any], record_count: int) -> dict[str, Any]:
    processing = document["processing"]
    durations = []
    complete = True
    failed = 0
    timeouts = 0
    fallbacks = 0
    for prediction in document["predictions"]:
        item = prediction["processing"]
        duration = item.get("duration_ms")
        if duration is None:
            complete = False
        else:
            durations.append(float(duration))
        if item.get("status") == "failed" or prediction["disposition"] == "failed":
            failed += 1
        if item.get("status") == "timeout":
            timeouts += 1
        if item.get("status") == "fallback":
            fallbacks += 1
    latency = {
        "sample_size": len(durations) if complete else 0,
        "mean_ms": (sum(durations) / len(durations)) if complete and durations else None,
        "median_ms": median(durations) if complete else None,
        "p95_ms": nearest_rank(durations, 95) if complete and len(durations) >= P95_MIN_SAMPLES else None,
        "p99_ms": nearest_rank(durations, 99) if complete and len(durations) >= P99_MIN_SAMPLES else None,
        "status": "measured" if complete and durations else "unavailable",
    }
    duration_ms = processing.get("duration_ms")
    throughput = None
    if isinstance(duration_ms, (int, float)) and not isinstance(duration_ms, bool) and duration_ms > 0:
        throughput = record_count / (float(duration_ms) / 1000)
    return {
        "total_duration_ms": duration_ms,
        "total_duration_status": "measured" if duration_ms is not None else "unavailable",
        "latency": latency,
        "throughput_records_per_second": throughput,
        "throughput_status": "measured" if throughput is not None else "unavailable",
        "retries": _measured_count(processing.get("retries")),
        "timeouts": _measured_count(processing.get("timeouts") if processing.get("timeouts") is not None else None),
        "fallbacks": _measured_count(processing.get("fallbacks")),
        "failed_processing": {"status": "measured", "value": failed},
        "observed_timeouts": {"status": "measured", "value": timeouts},
        "observed_fallbacks": {"status": "measured", "value": fallbacks},
        "model": _model_metrics(processing.get("model")),
        "recovery_rate": {
            "status": "unavailable",
            "value": None,
            "reason": "Fault recovery is not measured until the resilience system exists.",
        },
    }


def _measured_count(value: Any) -> dict[str, Any]:
    if value is None:
        return {"status": "unavailable", "value": None}
    return {"status": "measured", "value": value}


def _model_metrics(model: Any) -> dict[str, Any]:
    if not isinstance(model, dict):
        return {
            "status": "unavailable",
            "calls": None,
            "input_tokens": None,
            "output_tokens": None,
            "cost": None,
            "reason": "No model usage was reported. Unknown usage is not reported as zero.",
        }
    cost = model.get("cost") if model.get("cost_known") else None
    return {
        "status": "measured" if model.get("cost_known") else "partial",
        "calls": model.get("calls"),
        "input_tokens": model.get("input_tokens"),
        "output_tokens": model.get("output_tokens"),
        "cost": cost,
        "reason": None if model.get("cost_known") else "Model cost was not known and is not reported as zero.",
    }
