import hashlib
import hmac
import itertools
import json
import uuid

from app import clock
from app.config import settings
from tests.conftest import (
    PAYSTACK_SECRET,
    get_invoice,
    make_auth_headers,
    make_sent_invoice,
    record_manual_payment,
)


def paystack_post(client, payload=None, *, raw=None, secret=PAYSTACK_SECRET, signature=None):
    body = raw if raw is not None else json.dumps(payload).encode()
    if signature is None:
        signature = hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()
    return client.post(
        "/api/v1/webhooks/paystack",
        content=body,
        headers={"x-paystack-signature": signature, "content-type": "application/json"},
    )


_transaction_ids = itertools.count(1_000_000)  # unique per event: the test database is shared


def charge_event(owner, invoice, *, transaction_id=None, reference=None, amount=None, currency=None,
                 invoice_id=None, business_id=None):
    transaction_id = transaction_id if transaction_id is not None else next(_transaction_ids)
    return {
        "event": "charge.success",
        "data": {
            "id": transaction_id,
            "reference": reference or f"PSK-{transaction_id}",
            "status": "success",
            "amount": invoice["balance_minor"] if amount is None else amount,
            "currency": currency or invoice["currency"],
            "metadata": {
                "invoice_id": invoice_id or invoice["id"],
                "business_id": business_id or owner["business_id"],
            },
        },
    }


# ---------- Signature verification ----------

def test_webhook_with_wrong_signature_is_rejected_and_changes_nothing(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = paystack_post(client, charge_event(owner, invoice), signature="deadbeef")
    assert response.status_code == 401
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 0


def test_webhook_signed_with_another_secret_is_rejected(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = paystack_post(client, charge_event(owner, invoice), secret="sk_test_attacker")
    assert response.status_code == 401


def test_webhook_is_unavailable_when_secret_not_configured(client, owner, monkeypatch):
    monkeypatch.setattr(settings, "paystack_secret_key", "")
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = paystack_post(client, charge_event(owner, invoice))
    assert response.status_code == 503


def test_unknown_provider_is_404(client):
    response = client.post("/api/v1/webhooks/nobody", content=b"{}")
    assert response.status_code == 404


def test_malformed_json_with_valid_signature_is_400(client):
    response = paystack_post(client, raw=b"not json at all")
    assert response.status_code == 400


def test_non_payment_events_are_ignored(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    payload = charge_event(owner, invoice)
    payload["event"] = "transfer.success"
    response = paystack_post(client, payload)
    assert response.json()["status"] == "ignored"
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 0


# ---------- Applying verified payments ----------

def test_verified_full_payment_marks_invoice_paid(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = paystack_post(client, charge_event(owner, invoice))
    assert response.json()["status"] == "applied"
    updated = get_invoice(client, owner, invoice["id"])
    assert updated["paid_minor"] == 5000
    assert updated["balance_minor"] == 0
    assert updated["status"] == "paid"


def test_verified_partial_payment_leaves_balance_and_partially_paid_status(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    payload = charge_event(owner, invoice, amount=2000)
    assert paystack_post(client, payload).json()["status"] == "applied"
    updated = get_invoice(client, owner, invoice["id"])
    assert updated["paid_minor"] == 2000
    assert updated["balance_minor"] == 3000
    assert updated["status"] == "partially_paid"


def test_redelivered_event_is_not_applied_twice(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    payload = charge_event(owner, invoice, amount=2000)
    first = paystack_post(client, payload)
    second = paystack_post(client, payload)
    assert first.json()["status"] == "applied"
    assert second.json()["status"] == "duplicate"
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 2000


def test_same_provider_reference_under_new_event_id_is_not_applied_twice(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    first = paystack_post(client, charge_event(owner, invoice, transaction_id=1, reference="SAME-REF", amount=2000))
    second = paystack_post(client, charge_event(owner, invoice, transaction_id=2, reference="SAME-REF", amount=2000))
    assert first.json()["status"] == "applied"
    assert second.json()["status"] == "duplicate_reference"
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 2000


def test_currency_mismatch_is_recorded_as_rejected_not_applied(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000, currency="KES")
    response = paystack_post(client, charge_event(owner, invoice, currency="USD"))
    assert response.json()["status"] == "rejected:currency_mismatch"
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 0


def test_overpayment_is_rejected(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = paystack_post(client, charge_event(owner, invoice, amount=5001))
    assert response.json()["status"] == "rejected:exceeds_balance"
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 0


def test_event_for_unknown_invoice_is_rejected(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    payload = charge_event(owner, invoice, invoice_id=str(uuid.uuid4()))
    assert paystack_post(client, payload).json()["status"] == "rejected:unknown_invoice"


def test_event_naming_another_businesses_id_is_rejected(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    _, other_headers = make_auth_headers()
    other = client.post("/api/v1/businesses", json={"name": "Other"}, headers=other_headers).json()
    payload = charge_event(owner, invoice, business_id=other["id"])
    assert paystack_post(client, payload).json()["status"] == "rejected:unknown_invoice"
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 0


def test_payment_on_draft_invoice_is_rejected(client, owner):
    base = f"/api/v1/businesses/{owner['business_id']}/invoices"
    draft = client.post(
        base,
        json={"customer_id": owner["customer_id"], "reference": "DRAFT-1", "currency": "KES",
              "amount_minor": 5000, "due_date": "2030-01-01"},
        headers=owner["headers"],
    ).json()
    response = paystack_post(client, charge_event(owner, draft))
    assert response.json()["status"] == "rejected:invoice_not_payable"


# ---------- Manual confirmed payments ----------

def test_manual_payment_updates_balance(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = record_manual_payment(client, owner, invoice["id"], 1500, reference="QWE12345")
    assert response.status_code == 201
    assert response.json()["source"] == "manual"
    assert get_invoice(client, owner, invoice["id"])["balance_minor"] == 3500


def test_manual_payment_reference_cannot_be_recorded_twice(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    assert record_manual_payment(client, owner, invoice["id"], 1000, reference="DUP12345").status_code == 201
    second = record_manual_payment(client, owner, invoice["id"], 1000, reference="DUP12345")
    assert second.status_code == 409
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 1000


def test_manual_payment_over_balance_is_rejected(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = record_manual_payment(client, owner, invoice["id"], 5001)
    assert response.status_code == 409


def test_manual_payment_rejects_non_integer_amount(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    response = client.post(
        f"/api/v1/businesses/{owner['business_id']}/invoices/{invoice['id']}/payments/manual",
        json={"amount_minor": 10.5, "currency": "KES", "reference": "FLT12345"},
        headers=owner["headers"],
    )
    assert response.status_code == 422


def test_non_member_cannot_record_manual_payment(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    _, other_headers = make_auth_headers()
    response = client.post(
        f"/api/v1/businesses/{owner['business_id']}/invoices/{invoice['id']}/payments/manual",
        json={"amount_minor": 100, "currency": "KES", "reference": "INTRUDER1"},
        headers=other_headers,
    )
    assert response.status_code == 404


def test_payments_list_is_scoped_to_business(client, owner):
    invoice = make_sent_invoice(client, owner, amount=5000)
    record_manual_payment(client, owner, invoice["id"], 500, reference="LIST00001")
    own = client.get(f"/api/v1/businesses/{owner['business_id']}/payments", headers=owner["headers"]).json()
    assert len(own) == 1
    _, other_headers = make_auth_headers()
    assert client.get(f"/api/v1/businesses/{owner['business_id']}/payments", headers=other_headers).status_code == 404
