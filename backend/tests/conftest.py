import os
import tempfile
import time
import uuid
from datetime import date, timedelta

# Must be set before the app modules are imported, because settings load at import time.
_TMP_DIR = tempfile.mkdtemp(prefix="veyro-tests-")
TEST_JWT_SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
TEST_AUDIENCE = "rentpilot"
TEST_ISSUER = "rentpilot-api"
PAYSTACK_SECRET = "sk_test_local_only_not_a_real_key"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP_DIR}/test.db"
os.environ["JWT_SECRET_KEY"] = TEST_JWT_SECRET
os.environ["JWT_AUDIENCE"] = TEST_AUDIENCE
os.environ["PAYSTACK_SECRET_KEY"] = PAYSTACK_SECRET
os.environ["AUTO_CREATE_TABLES"] = "true"

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def tenant_payload(name: str = "Jane Client", **overrides) -> dict:
    """The minimum valid tenant. Every tenant needs a mobile number and house number."""
    payload = {"name": name, "phone": "0712345678", "unit_label": "A12"}
    payload.update(overrides)
    return payload


def make_auth_headers(
    user_id: str | None = None,
    *,
    expired: bool = False,
    audience: str = TEST_AUDIENCE,
    issuer: str = TEST_ISSUER,
):
    """Return (user_id, headers) for a token signed the way the API expects."""
    user_id = user_id or str(uuid.uuid4())
    now = int(time.time())
    claims = {
        "sub": user_id,
        "aud": audience,
        "iss": issuer,
        "iat": now,
        "exp": now - 60 if expired else now + 3600,
    }
    token = jwt.encode(claims, TEST_JWT_SECRET, algorithm="HS256")
    return user_id, {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client():
    # Entering the context runs the lifespan hook, which creates the tables.
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def owner(client):
    """A fresh user with one business and one tenant."""
    _, headers = make_auth_headers()
    business = client.post("/api/v1/businesses", json={"name": "Acme Studio"}, headers=headers).json()
    customer = client.post(
        f"/api/v1/businesses/{business['id']}/customers",
        json=tenant_payload("Jane Client", email="jane@example.com", country="KE"),
        headers=headers,
    ).json()
    return {"headers": headers, "business_id": business["id"], "customer_id": customer["id"]}


def make_sent_invoice(client, owner, *, amount=10_000, currency="KES", due=None, reference=None, customer_id=None):
    """Create an invoice and send it, so it accepts payments. Returns the sent invoice."""
    base = f"/api/v1/businesses/{owner['business_id']}/invoices"
    due = due or (date.today() + timedelta(days=10))
    created = client.post(
        base,
        json={
            "customer_id": customer_id or owner["customer_id"],
            "reference": reference or f"INV-{uuid.uuid4().hex[:10]}",
            "currency": currency,
            "amount_minor": amount,
            "due_date": due.isoformat(),
        },
        headers=owner["headers"],
    ).json()
    return client.post(f"{base}/{created['id']}/send", headers=owner["headers"]).json()


def get_invoice(client, owner, invoice_id):
    rows = client.get(f"/api/v1/businesses/{owner['business_id']}/invoices", headers=owner["headers"]).json()
    return next(row for row in rows if row["id"] == invoice_id)


def record_manual_payment(client, owner, invoice_id, amount, reference=None, currency="KES"):
    return client.post(
        f"/api/v1/businesses/{owner['business_id']}/invoices/{invoice_id}/payments/manual",
        json={"amount_minor": amount, "currency": currency, "reference": reference or f"REF{uuid.uuid4().hex[:10]}"},
        headers=owner["headers"],
    )
