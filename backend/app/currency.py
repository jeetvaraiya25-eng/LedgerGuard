"""Supported ISO 4217 currencies. All eight use two decimal minor units."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Currency:
    code: str
    name: str
    symbol: str
    minor_units: int = 2


CURRENCIES: tuple[Currency, ...] = (
    Currency("USD", "US Dollar", "$"),
    Currency("INR", "Indian Rupee", "₹"),
    Currency("EUR", "Euro", "€"),
    Currency("GBP", "British Pound", "£"),
    Currency("AED", "UAE Dirham", "د.إ"),
    Currency("SGD", "Singapore Dollar", "S$"),
    Currency("CAD", "Canadian Dollar", "CA$"),
    Currency("AUD", "Australian Dollar", "A$"),
)

SUPPORTED_CODES: tuple[str, ...] = tuple(item.code for item in CURRENCIES)
SUPPORTED_SET = frozenset(SUPPORTED_CODES)
DEFAULT_CURRENCY = "USD"


def normalize_currency(value: object) -> str | None:
    """Return a supported ISO code, or None when the value is missing or unsupported."""
    if not isinstance(value, str):
        return None
    code = value.strip().upper()
    if code in SUPPORTED_SET:
        return code
    return None


def require_currency(value: object, *, field: str = "currency") -> str:
    code = normalize_currency(value)
    if code is None:
        raise ValueError(field)
    return code


def currency_check_sql(column: str) -> str:
    allowed = ", ".join(f"'{code}'" for code in SUPPORTED_CODES)
    return f"{column} IN ({allowed})"
