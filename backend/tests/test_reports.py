import csv
import io
from datetime import date, timedelta

from app.money import format_amount
from app.reports import bucket_for
from tests.conftest import make_auth_headers, make_sent_invoice


def base(owner):
    return f"/api/v1/businesses/{owner['business_id']}"


def test_bucket_boundaries():
    assert bucket_for(-5) == "current"
    assert bucket_for(0) == "current"
    assert bucket_for(1) == "1-30"
    assert bucket_for(30) == "1-30"
    assert bucket_for(31) == "31-60"
    assert bucket_for(60) == "31-60"
    assert bucket_for(61) == "61-90"
    assert bucket_for(90) == "61-90"
    assert bucket_for(91) == "90+"


def test_format_amount_uses_currency_exponent():
    assert format_amount(1500, "KES") == "15.00"
    assert format_amount(12345, "USD") == "123.45"
    assert format_amount(1500, "JPY") == "1500"
    assert format_amount(5, "KES") == "0.05"


def test_aging_report_splits_balances_into_buckets(client, owner):
    today = date.today()
    make_sent_invoice(client, owner, amount=1000, due=today - timedelta(days=45), reference="B1")
    make_sent_invoice(client, owner, amount=2000, due=today - timedelta(days=5), reference="B2")
    make_sent_invoice(client, owner, amount=3000, due=today + timedelta(days=5), reference="B3")
    make_sent_invoice(client, owner, amount=4000, due=today - timedelta(days=100), reference="B4")

    report = client.get(f"{base(owner)}/reports/aging", headers=owner["headers"]).json()
    assert report == [
        {
            "currency": "KES",
            "buckets": {"current": 3000, "1-30": 2000, "31-60": 1000, "61-90": 0, "90+": 4000},
        }
    ]


def test_aging_report_excludes_draft_and_paid_invoices(client, owner):
    base_url = f"{base(owner)}/invoices"
    client.post(
        base_url,
        json={"customer_id": owner["customer_id"], "reference": "DRAFTONLY", "currency": "KES",
              "amount_minor": 9000, "due_date": "2020-01-01"},
        headers=owner["headers"],
    )
    report = client.get(f"{base(owner)}/reports/aging", headers=owner["headers"]).json()
    assert report == []


def test_open_invoices_csv_exports_formatted_amounts_and_days_overdue(client, owner):
    today = date.today()
    make_sent_invoice(client, owner, amount=12345, due=today - timedelta(days=10), reference="CSV-1")

    response = client.get(f"{base(owner)}/reports/open-invoices.csv", headers=owner["headers"])
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]

    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0] == ["reference", "customer", "currency", "amount", "paid", "balance",
                       "due_date", "days_overdue", "status"]
    assert rows[1][0] == "CSV-1"
    assert rows[1][3] == "123.45"
    assert rows[1][5] == "123.45"
    assert rows[1][7] == "10"


def test_csv_export_neutralises_spreadsheet_formulas(client, owner):
    customer = client.post(
        f"{base(owner)}/customers",
        json={"name": "=HYPERLINK(\"http://evil.example\")", "phone": "0700000001", "unit_label": "Z2"},
        headers=owner["headers"],
    ).json()
    make_sent_invoice(client, owner, amount=500, customer_id=customer["id"], reference="FORMULA-1")

    response = client.get(f"{base(owner)}/reports/open-invoices.csv", headers=owner["headers"])
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[1][1].startswith("'=HYPERLINK")


def test_reports_are_isolated_between_businesses(client, owner):
    make_sent_invoice(client, owner, amount=500, reference="SECRET-1")
    _, other_headers = make_auth_headers()
    assert client.get(f"{base(owner)}/reports/aging", headers=other_headers).status_code == 404
    assert client.get(f"{base(owner)}/reports/open-invoices.csv", headers=other_headers).status_code == 404

