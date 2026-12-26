import re
import secrets

PHONE_PATTERN = re.compile(r"^\+\d{8,15}$")
PAYMENT_NUMBER_PATTERN = re.compile(r"^\d{5,7}$")


def normalize_phone(raw: str) -> str:
    """Return the number in international format, e.g. +254712345678. Accepts 0712..., 712..., 254... and +254...."""
    cleaned = re.sub(r"[\s\-()./]", "", raw or "")
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    elif cleaned.startswith("0") and len(cleaned) == 10:
        cleaned = "+254" + cleaned[1:]
    elif len(cleaned) == 9 and cleaned[0] in "17":
        cleaned = "+254" + cleaned
    elif cleaned.startswith("254") and len(cleaned) == 12:
        cleaned = "+" + cleaned
    if not PHONE_PATTERN.fullmatch(cleaned):
        raise ValueError("Enter a valid mobile number, for example 0712 345 678 or +254 712 345 678")
    return cleaned


def normalize_payment_number(raw: str | None) -> str | None:
    """Paybill and Till numbers are digits only. Blank means not set."""
    if raw is None:
        return None
    cleaned = raw.strip()
    if cleaned == "":
        return None
    if not PAYMENT_NUMBER_PATTERN.fullmatch(cleaned):
        raise ValueError("Paybill and Till numbers must be 5 to 7 digits")
    return cleaned


def make_account_code(unit_label: str | None) -> str:
    """A short, unpredictable code the tenant types as the Paybill account number, e.g. A12-4821."""
    prefix = re.sub(r"[^A-Za-z0-9]", "", unit_label or "").upper()[:8] or "T"
    return f"{prefix}-{secrets.randbelow(10000):04d}"
