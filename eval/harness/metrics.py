"""Ratio helpers. A zero denominator is null, not a perfect score and not a zero score."""

from typing import Any


def ratio(numerator: int, denominator: int) -> dict[str, Any]:
    if denominator == 0:
        return {"numerator": numerator, "denominator": 0, "value": None}
    return {"numerator": numerator, "denominator": denominator, "value": numerator / denominator}


def f1_ratio(true_positive: int, false_positive: int, false_negative: int) -> dict[str, Any]:
    """F1 = 2tp / (2tp + fp + fn). Both empty link sets leave the value unset."""
    return ratio(2 * true_positive, 2 * true_positive + false_positive + false_negative)


def link_scores(expected: set[Any], predicted: set[Any]) -> dict[str, dict[str, Any]]:
    true_positive = len(expected & predicted)
    false_positive = len(predicted - expected)
    false_negative = len(expected - predicted)
    precision = ratio(true_positive, len(predicted))
    recall = ratio(true_positive, len(expected))
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1_ratio(true_positive, false_positive, false_negative),
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
    }


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2


def nearest_rank(values: list[float], percentile: float) -> float | None:
    """Ceil rank on the sorted sample. `percentile` is in the 0-100 range."""
    if not values:
        return None
    ordered = sorted(values)
    rank = int(percentile / 100 * len(ordered) + 0.999999999)
    index = min(len(ordered), max(1, rank)) - 1
    return float(ordered[index])
