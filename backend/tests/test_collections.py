from datetime import date, timedelta

from app import clock
from tests.conftest import (
    get_invoice,
    make_auth_headers,
    make_sent_invoice,
    record_manual_payment,
)


def base(owner):
    return f"/api/v1/businesses/{owner['business_id']}"


def create_promise(client, owner, invoice_id, amount, when=None, headers=None):
    when = when or (date.today() + timedelta(days=1))
    return client.post(
        f"{base(owner)}/invoices/{invoice_id}/promises",
        json={"promised_minor": amount, "promised_date": when.isoformat()},
        headers=headers or owner["headers"],
    )


def list_promises(client, owner, status=None):
    url = f"{base(owner)}/promises" + (f"?status={status}" if status else "")
    return client.get(url, headers=owner["headers"]).json()


def sweep(client, owner):
    return client.post(f"{base(owner)}/promises/sweep", headers=owner["headers"]).json()


def advance_clock(monkeypatch, days):
    monkeypatch.setattr(clock, "today", lambda: date.today() + timedelta(days=days))


def queue(client, owner):
    return client.get(f"{base(owner)}/collections/queue", headers=owner["headers"]).json()


# ---------- Promise creation rules ----------

def test_promise_is_pending_and_does_not_change_the_balance(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    response = create_promise(client, owner, invoice["id"], 10_000)
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert get_invoice(client, owner, invoice["id"])["paid_minor"] == 0


def test_promise_cannot_be_dated_in_the_past(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    response = create_promise(client, owner, invoice["id"], 1000, when=date.today() - timedelta(days=1))
    assert response.status_code == 422


def test_promise_cannot_exceed_outstanding_balance(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    assert create_promise(client, owner, invoice["id"], 10_001).status_code == 409


def test_promise_on_draft_invoice_is_rejected(client, owner):
    draft = client.post(
        f"{base(owner)}/invoices",
        json={"customer_id": owner["customer_id"], "reference": "P-DRAFT", "currency": "KES",
              "amount_minor": 5000, "due_date": "2030-01-01"},
        headers=owner["headers"],
    ).json()
    assert create_promise(client, owner, draft["id"], 1000).status_code == 409


# ---------- Fulfilment: only real money counts ----------

def test_promise_is_fulfilled_by_payment_received_after_it_was_made(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    create_promise(client, owner, invoice["id"], 10_000)
    record_manual_payment(client, owner, invoice["id"], 10_000)

    promises = list_promises(client, owner)
    assert promises[0]["status"] == "fulfilled"
    assert promises[0]["resolved_at"] is not None
    assert get_invoice(client, owner, invoice["id"])["status"] == "paid"


def test_payment_received_before_the_promise_does_not_fulfil_it(client, owner, monkeypatch):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    record_manual_payment(client, owner, invoice["id"], 3000)
    create_promise(client, owner, invoice["id"], 7000)

    advance_clock(monkeypatch, 2)
    counts = sweep(client, owner)
    assert counts == {"fulfilled": 0, "partially_fulfilled": 0, "missed": 1}
    assert list_promises(client, owner)[0]["status"] == "missed"


def test_partial_payment_after_promise_resolves_as_partially_fulfilled(client, owner, monkeypatch):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    create_promise(client, owner, invoice["id"], 8000)
    record_manual_payment(client, owner, invoice["id"], 4000)

    advance_clock(monkeypatch, 2)
    counts = sweep(client, owner)
    assert counts["partially_fulfilled"] == 1
    assert list_promises(client, owner)[0]["status"] == "partially_fulfilled"


def test_promise_is_not_resolved_before_its_date(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    create_promise(client, owner, invoice["id"], 10_000)
    counts = sweep(client, owner)
    assert counts == {"fulfilled": 0, "partially_fulfilled": 0, "missed": 0}
    assert list_promises(client, owner)[0]["status"] == "pending"


# ---------- Missed promises and the queue ----------

def test_missed_promise_puts_invoice_at_high_priority_with_a_reason(client, owner, monkeypatch):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    create_promise(client, owner, invoice["id"], 10_000)
    advance_clock(monkeypatch, 2)
    sweep(client, owner)

    items = queue(client, owner)
    assert len(items) == 1
    assert items[0]["priority"] == "high"
    assert any("promise" in reason for reason in items[0]["reasons"])


def test_queue_orders_critical_before_low(client, owner):
    old = make_sent_invoice(client, owner, amount=1000, due=date.today() - timedelta(days=120), reference="OLD")
    recent = make_sent_invoice(client, owner, amount=1000, due=date.today() + timedelta(days=5), reference="NEW")
    items = queue(client, owner)
    assert [item["reference"] for item in items] == ["OLD", "NEW"]
    assert items[0]["priority"] == "critical"
    assert items[1]["priority"] == "low"


def test_aging_rules_set_priority_bands(client, owner):
    make_sent_invoice(client, owner, amount=1000, due=date.today() - timedelta(days=45), reference="A45")
    make_sent_invoice(client, owner, amount=1000, due=date.today() - timedelta(days=70), reference="A70")
    priorities = {item["reference"]: item["priority"] for item in queue(client, owner)}
    assert priorities == {"A45": "medium", "A70": "high"}


def test_repeated_missed_promises_raise_customer_risk(client, owner, monkeypatch):
    first = make_sent_invoice(client, owner, amount=10_000, reference="R1")
    second = make_sent_invoice(client, owner, amount=10_000, reference="R2")
    create_promise(client, owner, first["id"], 10_000)
    create_promise(client, owner, second["id"], 10_000)
    advance_clock(monkeypatch, 2)
    sweep(client, owner)

    priorities = {item["reference"]: item["priority"] for item in queue(client, owner)}
    assert priorities == {"R1": "high", "R2": "high"}
    reasons_r1 = next(item for item in queue(client, owner) if item["reference"] == "R1")["reasons"]
    assert any("missed 2 promises" in reason for reason in reasons_r1)


def test_priority_override_requires_a_reason(client, owner):
    invoice = make_sent_invoice(client, owner, amount=1000)
    response = client.post(
        f"{base(owner)}/invoices/{invoice['id']}/priority",
        json={"priority": "low"},
        headers=owner["headers"],
    )
    assert response.status_code == 422


def test_priority_override_is_applied_and_explained(client, owner):
    invoice = make_sent_invoice(client, owner, amount=1000, due=date.today() - timedelta(days=120))
    client.post(
        f"{base(owner)}/invoices/{invoice['id']}/priority",
        json={"priority": "low", "reason": "Client is paying in instalments"},
        headers=owner["headers"],
    )
    item = queue(client, owner)[0]
    assert item["priority"] == "low"
    assert any("Client is paying in instalments" in reason for reason in item["reasons"])


def test_clearing_override_returns_control_to_rules(client, owner):
    invoice = make_sent_invoice(client, owner, amount=1000, due=date.today() - timedelta(days=120))
    url = f"{base(owner)}/invoices/{invoice['id']}/priority"
    client.post(url, json={"priority": "low", "reason": "temporary"}, headers=owner["headers"])
    client.post(url, json={"priority": None}, headers=owner["headers"])
    assert queue(client, owner)[0]["priority"] == "critical"


# ---------- Cancel, sweep and analytics ----------

def test_only_pending_promises_can_be_cancelled(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    promise = create_promise(client, owner, invoice["id"], 5000).json()
    cancel = f"{base(owner)}/promises/{promise['id']}/cancel"
    assert client.post(cancel, headers=owner["headers"]).json()["status"] == "cancelled"
    assert client.post(cancel, headers=owner["headers"]).status_code == 409


def test_promise_analytics_report_fulfilment_rate_and_collections(client, owner, monkeypatch):
    kept = make_sent_invoice(client, owner, amount=10_000, reference="KEPT")
    broken = make_sent_invoice(client, owner, amount=10_000, reference="BROKEN")
    create_promise(client, owner, kept["id"], 10_000)
    record_manual_payment(client, owner, kept["id"], 10_000)
    create_promise(client, owner, broken["id"], 10_000)

    advance_clock(monkeypatch, 2)
    sweep(client, owner)

    analytics = client.get(f"{base(owner)}/analytics/promises", headers=owner["headers"]).json()
    assert len(analytics) == 1
    kes = analytics[0]
    assert kes["currency"] == "KES"
    assert kes["promises_made"] == 2
    assert kes["fulfilled"] == 1
    assert kes["missed"] == 1
    assert kes["fulfilment_rate"] == 0.5
    assert kes["amount_promised_minor"] == 20_000
    assert kes["amount_fulfilled_minor"] == 10_000
    assert kes["amount_collected_minor"] == 10_000


def test_promise_status_filter(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    create_promise(client, owner, invoice["id"], 5000)
    assert len(list_promises(client, owner, status="pending")) == 1
    assert list_promises(client, owner, status="missed") == []


# ---------- Tenant isolation ----------

def test_other_businesses_cannot_see_or_touch_collections(client, owner):
    invoice = make_sent_invoice(client, owner, amount=10_000)
    _, other_headers = make_auth_headers()
    assert client.get(f"{base(owner)}/collections/queue", headers=other_headers).status_code == 404
    assert client.get(f"{base(owner)}/promises", headers=other_headers).status_code == 404
    assert create_promise(client, owner, invoice["id"], 1000, headers=other_headers).status_code == 404
    assert client.post(f"{base(owner)}/promises/sweep", headers=other_headers).status_code == 404
