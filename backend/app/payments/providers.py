"""Provider adapters. Each adapter verifies webhook authenticity and turns the provider's payload
into a ParsedEvent. Adapters never change balances; the payment service does that.

The Paystack adapter implements the signing scheme described in Paystack's webhook documentation
(x-paystack-signature = HMAC-SHA512 of the raw body using the secret key). It has been tested
against locally generated signatures only. Confirm against live or sandbox events before relying on it.
"""

import hashlib
import hmac
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from app.config import settings


class InvalidEvent(ValueError):
    """Raised when a verified-authentic payload is structurally unusable."""


@dataclass(frozen=True)
class ParsedEvent:
    event_id: str  # stable id used for idempotency
    event_type: str
    provider_reference: str | None
    amount_minor: int | None
    currency: str | None
    invoice_id: str | None  # from our own metadata, set when the payment was initialised
    business_id: str | None


class PaymentProvider(Protocol):
    name: str

    def is_configured(self) -> bool: ...

    def verify_signature(self, body: bytes, headers: Mapping[str, str]) -> bool: ...

    def parse_event(self, body: bytes) -> ParsedEvent: ...


class PaystackProvider:
    name = "paystack"
    signature_header = "x-paystack-signature"

    def __init__(self, secret_key: str) -> None:
        self._secret_key = secret_key

    def is_configured(self) -> bool:
        return bool(self._secret_key)

    def verify_signature(self, body: bytes, headers: Mapping[str, str]) -> bool:
        if not self.is_configured():
            return False
        provided = headers.get(self.signature_header, "")
        expected = hmac.new(self._secret_key.encode(), body, hashlib.sha512).hexdigest()
        return hmac.compare_digest(provided, expected)

    def parse_event(self, body: bytes) -> ParsedEvent:
        try:
            payload = json.loads(body)
        except ValueError as exc:
            raise InvalidEvent("body is not valid JSON") from exc
        if not isinstance(payload, dict):
            raise InvalidEvent("payload must be a JSON object")

        event_type = payload.get("event")
        data = payload.get("data")
        if not isinstance(event_type, str) or not isinstance(data, dict):
            raise InvalidEvent("payload is missing event or data")

        transaction_id = data.get("id")
        if transaction_id is None:
            raise InvalidEvent("payload is missing the transaction id")

        amount = data.get("amount")
        if amount is not None and (not isinstance(amount, int) or isinstance(amount, bool)):
            raise InvalidEvent("amount must be an integer in minor units")

        metadata = data.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}

        reference = data.get("reference")
        currency = data.get("currency")
        return ParsedEvent(
            event_id=f"{event_type}:{transaction_id}",
            event_type=event_type,
            provider_reference=str(reference) if reference else None,
            amount_minor=amount,
            currency=currency if isinstance(currency, str) else None,
            invoice_id=metadata.get("invoice_id"),
            business_id=metadata.get("business_id"),
        )


def get_provider(name: str) -> PaymentProvider | None:
    """Return the adapter for a provider name. Settings are read at call time so they can be changed in tests."""
    if name == "paystack":
        return PaystackProvider(settings.paystack_secret_key)
    return None
