from datetime import date, timedelta

from tests.conftest import make_auth_headers


def invoice_payload(customer_id, reference, amount_minor, due_date, currency="KES"):
    return {
        "customer_id": customer_id,
        "reference": reference,
        "currency": currency,
        "amount_minor": amount_minor,
        "due_date": due_date.isoformat(),
    }


# ---------- Health and authentication ----------

def test_health_is_public(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_requests_without_token_are_rejected(client):
    assert client.get("/api/v1/businesses").status_code == 401


def test_invalid_signature_is_rejected(client):
    response = client.get("/api/v1/businesses", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_expired_token_is_rejected(client):
    _, headers = make_auth_headers(expired=True)
    assert client.get("/api/v1/businesses", headers=headers).status_code == 401


def test_wrong_audience_is_rejected(client):
    _, headers = make_auth_headers(audience="anon")
    assert client.get("/api/v1/businesses", headers=headers).status_code == 401


# ---------- Businesses and tenant isolation ----------

def test_creating_a_business_makes_creator_a_member(client):
    _, headers = make_auth_headers()
    created = client.post("/api/v1/businesses", json={"name": "Solo Dev"}, headers=headers)
    assert created.status_code == 201
    listed = client.get("/api/v1/businesses", headers=headers).json()
    assert [b["name"] for b in listed] == ["Solo Dev"]


def test_business_list_only_shows_own_businesses(client, owner):
    _, other_headers = make_auth_headers()
    assert client.get("/api/v1/businesses", headers=other_headers).json() == []


def test_non_member_cannot_read_another_businesses_customers(client, owner):
    _, other_headers = make_auth_headers()
    response = client.get(
        f"/api/v1/businesses/{owner['business_id']}/customers", headers=other_headers
    )
    assert response.status_code == 404


def test_non_member_cannot_read_another_businesses_invoices(client, owner):
    _, other_headers = make_auth_headers()
    response = client.get(
        f"/api/v1/businesses/{owner['business_id']}/invoices", headers=other_headers
    )
    assert response.status_code == 404


def test_non_member_cannot_create_customer_in_another_business(client, owner):
    _, other_headers = make_auth_headers()
    response = client.post(
        f"/api/v1/businesses/{owner['business_id']}/customers",
        json={"name": "Intruder"},
        headers=other_headers,
    )
    assert response.status_code == 404


def test_invoice_cannot_reference_customer_from_another_business(client, owner):
    _, other_headers = make_auth_headers()
    other_business = client.post(
        "/api/v1/businesses", json={"name": "Other Co"}, headers=other_headers
    ).json()
    other_customer = client.post(
        f"/api/v1/businesses/{other_business['id']}/customers",
        json={"name": "Their Customer", "phone": "0700000000", "unit_label": "Z1"},
        headers=other_headers,
    ).json()

    response = client.post(
        f"/api/v1/businesses/{owner['business_id']}/invoices",
        json=invoice_payload(other_customer["id"], "INV-X", 1000, date.today()),
        headers=owner["headers"],
    )
    assert response.status_code == 404


# ---------- Money validation ----------

def test_float_amounts_are_rejected(client, owner):
    response = client.post(
        f"/api/v1/businesses/{owner['business_id']}/invoices",
        json=invoice_payload(owner["customer_id"], "INV-F", 10.5, date.today()),
        headers=owner["headers"],
    )
    assert response.status_code == 422


def test_zero_or_negative_amounts_are_rejected(client, owner):
    for amount in (0, -100):
        response = client.post(
            f"/api/v1/businesses/{owner['business_id']}/invoices",
            json=invoice_payload(owner["customer_id"], f"INV-{amount}", amount, date.today()),
            headers=owner["headers"],
        )
        assert response.status_code == 422


def test_invalid_currency_code_is_rejected(client, owner):
    response = client.post(
        f"/api/v1/businesses/{owner['business_id']}/invoices",
        json=invoice_payload(owner["customer_id"], "INV-C", 1000, date.today(), currency="kes"),
        headers=owner["headers"],
    )
    assert response.status_code == 422


def test_duplicate_invoice_reference_returns_conflict(client, owner):
    url = f"/api/v1/businesses/{owner['business_id']}/invoices"
    payload = invoice_payload(owner["customer_id"], "INV-DUP", 1000, date.today())
    assert client.post(url, json=payload, headers=owner["headers"]).status_code == 201
    assert client.post(url, json=payload, headers=owner["headers"]).status_code == 409


# ---------- Invoice lifecycle and summary ----------

def test_new_invoice_is_draft_and_only_sent_invoices_count_toward_summary(client, owner):
    url = f"/api/v1/businesses/{owner['business_id']}/invoices"
    created = client.post(
        url,
        json=invoice_payload(owner["customer_id"], "INV-DRAFT", 5000, date.today() + timedelta(days=10)),
        headers=owner["headers"],
    ).json()
    assert created["status"] == "draft"

    summary = client.get(f"{url}/summary", headers=owner["headers"]).json()
    assert summary == []


def test_sending_an_invoice_twice_is_rejected(client, owner):
    base = f"/api/v1/businesses/{owner['business_id']}/invoices"
    created = client.post(
        base,
        json=invoice_payload(owner["customer_id"], "INV-SEND2", 1000, date.today()),
        headers=owner["headers"],
    ).json()
    first = client.post(f"{base}/{created['id']}/send", headers=owner["headers"])
    second = client.post(f"{base}/{created['id']}/send", headers=owner["headers"])
    assert first.status_code == 200
    assert first.json()["status"] == "sent"
    assert second.status_code == 409


def test_summary_separates_outstanding_from_overdue_per_currency(client, owner):
    base = f"/api/v1/businesses/{owner['business_id']}/invoices"
    today = date.today()

    overdue = client.post(
        base,
        json=invoice_payload(owner["customer_id"], "INV-OLD", 10000, today - timedelta(days=5)),
        headers=owner["headers"],
    ).json()
    current = client.post(
        base,
        json=invoice_payload(owner["customer_id"], "INV-NEW", 5000, today + timedelta(days=30)),
        headers=owner["headers"],
    ).json()
    usd = client.post(
        base,
        json=invoice_payload(owner["customer_id"], "INV-USD", 2000, today + timedelta(days=30), currency="USD"),
        headers=owner["headers"],
    ).json()

    for invoice in (overdue, current, usd):
        client.post(f"{base}/{invoice['id']}/send", headers=owner["headers"])

    summary = client.get(f"{base}/summary", headers=owner["headers"]).json()
    by_currency = {row["currency"]: row for row in summary}

    assert by_currency["KES"] == {
        "currency": "KES",
        "outstanding_minor": 15000,
        "overdue_minor": 10000,
        "open_invoices": 2,
    }
    assert by_currency["USD"] == {
        "currency": "USD",
        "outstanding_minor": 2000,
        "overdue_minor": 0,
        "open_invoices": 1,
    }


def test_invoice_balance_is_amount_minus_paid(client, owner):
    base = f"/api/v1/businesses/{owner['business_id']}/invoices"
    created = client.post(
        base,
        json=invoice_payload(owner["customer_id"], "INV-BAL", 7500, date.today()),
        headers=owner["headers"],
    ).json()
    assert created["amount_minor"] == 7500
    assert created["paid_minor"] == 0
    assert created["balance_minor"] == 7500

