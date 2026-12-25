from decimal import Decimal

# ISO 4217 currencies whose minor unit has zero decimal places.
# Verify against the current ISO 4217 table before production use; this list is not exhaustive.
_ZERO_DECIMAL = frozenset({"JPY", "KRW", "VND", "XAF", "XOF", "RWF", "UGX"})


def minor_unit_exponent(currency: str) -> int:
    return 0 if currency in _ZERO_DECIMAL else 2


def format_amount(amount_minor: int, currency: str) -> str:
    """Render integer minor units as a plain decimal string, e.g. 1500 KES -> '15.00'."""
    exponent = minor_unit_exponent(currency)
    value = Decimal(amount_minor).scaleb(-exponent)
    return f"{value:.{exponent}f}"
