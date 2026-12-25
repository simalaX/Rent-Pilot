# RentPilot Backend

FastAPI service for RentPilot, a property rent and collections platform.

## What is implemented

**Accounts and authentication**
- Backend-owned email/password accounts with PBKDF2 password hashes and HS256 session tokens.
- Google OAuth handled server-side when Google client credentials are configured.
- HttpOnly session cookies for browser auth, with bearer-token support for API clients.
- Password reset tokens are single-use, hashed in the database, and delivered through configured SMTP.
- Businesses. The creator becomes the owner.
- Tenant isolation on every business route. Non-members get `404`, so existence is not leaked.

**Customers and invoices**
- Customers: create and list.
- Invoices: create (draft), list, send (draft to sent).
- Money stored as integer minor units with ISO 4217 currency codes. Float amounts are rejected.
- Invoice references are unique per business. A customer must belong to the same business as the invoice.

**Payments**
- Paystack webhook (`POST /api/v1/webhooks/paystack`):
  - Verifies `x-paystack-signature` (HMAC-SHA512 of the raw body) before parsing anything.
  - Idempotent: duplicate events and duplicate provider references are never applied twice.
  - Validates currency, amount and invoice ownership. Rejections are recorded with a reason, not applied.
  - Returns 503 until `PAYSTACK_SECRET_KEY` is set.
- Manual confirmed payments (`POST .../payments/manual`): a business user records a payment they have confirmed. The reference must be unique.
- Payments list.
- Invoice status moves from `sent` to `partially_paid` to `paid` according to recorded payments. Status never changes from a customer's claim.

**Promises to pay**
- Create a promise on an open invoice. It cannot be dated in the past or exceed the balance.
- A promise is never a payment. It becomes `fulfilled` only when the full amount has been received after the promise was made.
- `POST .../promises/sweep` resolves promises past their date as `fulfilled`, `partially_fulfilled` or `missed`. Schedule it once a background worker exists.
- Cancel a pending promise. List promises, filterable by status.

**Collections**
- Rules-based priority queue. Each item lists the reasons for its priority:
  - more than 90 days overdue: critical; 61 to 90: high; 31 to 60: medium;
  - a missed promise on the invoice: high;
  - a customer with two or more missed promises: medium.
- Manual priority override, which requires a reason and is shown alongside the rules.

**Reports and analytics**
- Aging report per currency: current, 1-30, 31-60, 61-90 and 90+ days.
- CSV export of open invoices. Cells that spreadsheet apps would run as formulas are neutralised.
- Promise analytics per currency: promises made, outcomes, fulfilment rate (fulfilled divided by resolved), promised and collected amounts.

**Database**
- Alembic migrations, with an initial migration (`migrations/versions`). `alembic check` reports no drift against the models.

**Tests**
- 66 automated tests (`pytest`), covering authentication, tenant isolation, money validation, webhook signatures, idempotency, promise rules, queue priorities, aging buckets and CSV safety.

## What is not implemented yet

These are real gaps, not planned polish:

- **Other payment providers.** Only Paystack has an adapter. M-Pesa Daraja, Flutterwave, Stripe, PayPal and China-market adapters (Alipay, WeChat Pay, UnionPay) are not built.
- **Paystack live verification.** The signature scheme follows Paystack's documentation and is tested against locally generated signatures only. Confirm it with sandbox webhook events before relying on it.
- **Subscription billing for Veyro itself.** Trials, plans, entitlements, and the Cooperative Bank manual M-Pesa verification flow are not built.
- **Notifications.** No email, SMS, or reminder scheduler. The sweep endpoint must be triggered manually or by an external cron.
- **Reconciliation.** No bank-statement import or transaction matching.
- **Team roles.** Membership roles exist in the data model, but only `owner` is created and checked. There are no role-based permissions yet.
- **Account email verification.** Registration currently creates accounts immediately; add verification before production if required.
- **Session revocation.** Access sessions expire after one hour; server-side revocation is not implemented yet.
- **Public invoice pages and PDF generation.**
- **Value-based priority.** Priority rules do not yet weigh invoice size.
- **Partial-payment promise follow-up.** A promise resolved as `partially_fulfilled` is not revisited if the rest is paid later.
- **Postgres testing.** The test suite runs on SQLite. The migrations and the asyncpg driver have not been run against Postgres in this environment.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # then edit values
alembic upgrade head          # create the schema
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

## Test

```bash
pytest -q
```

Tests use an isolated SQLite database in a temporary directory, sign tokens with a test secret, and use a test Paystack secret. They do not contact Google, email, or any payment provider.

## Docker

```bash
docker build -t veyro-backend .
docker run --env-file .env -p 8000:8000 veyro-backend
```

The container runs `alembic upgrade head` before starting the API.

## Configuration

See `.env.example`. Never commit `.env`. The JWT secret, Google OAuth client secret, SMTP password, database password and Paystack secret key are server-side secrets.

### Authentication configuration

- Set `JWT_SECRET_KEY` to a long random secret before deploying.
- Set `FRONTEND_URL` to the frontend origin and include it in `CORS_ORIGINS`.
- To enable Google sign-in, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Register `${BACKEND_PUBLIC_URL}/api/v1/auth/google/callback` as the Google OAuth redirect URI.
- To enable password resets, configure the SMTP settings. The reset email link returns to the frontend.
