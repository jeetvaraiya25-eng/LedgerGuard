"""Provider error categories. Permanent failures are not retried."""

from app.llm_client.errors import ProviderError

CATEGORIES = frozenset(
    {
        "rate_limit",
        "timeout",
        "unavailable",
        "authentication",
        "missing_configuration",
        "invalid_model",
        "malformed_json",
        "invalid_response",
        "schema_validation",
        "context_limit",
        "tool_failure",
        "budget_exhausted",
        "payment_required",
        "cancellation",
        "unexpected",
    }
)

RETRYABLE = frozenset(
    {
        "rate_limit",
        "timeout",
        "unavailable",
        "malformed_json",
        "invalid_response",
        "schema_validation",
        "tool_failure",
        "unexpected",
    }
)

PERMANENT = frozenset(
    {
        "authentication",
        "missing_configuration",
        "invalid_model",
        "context_limit",
        "budget_exhausted",
        "payment_required",
        "cancellation",
    }
)


def is_retryable(category: str, allowed: frozenset[str] | None = None) -> bool:
    if category in PERMANENT:
        return False
    return category in (allowed or RETRYABLE)


def as_provider_error(exc: Exception) -> ProviderError:
    if isinstance(exc, ProviderError):
        return exc
    return ProviderError("unexpected")
