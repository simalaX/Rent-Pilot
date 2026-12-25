# Veyro Frontend

Next.js (App Router) and TypeScript client for the Veyro backend. It signs users in with Supabase Auth and calls the FastAPI API with their access token.

## What is included

- **Sign-in and sign-up** through Supabase email and password.
- **Auth guard:** the app redirects to `/login` when there is no session, and when the session ends.
- **Business onboarding:** a first-run form creates the first business. A switcher in the header changes the active business. Every API call is scoped to it.
- **Overview:** outstanding and overdue balances per currency, an aging bar per currency, and the top collection priorities. All figures come from the API.
- **Invoices:** create a draft, send it, record a manual payment with its confirmed reference. Amounts are entered as decimals and sent as integer minor units.
- **Customers:** create and list.
- **Collections:** promise analytics per currency, the priority queue with reasons, record a promise to pay, set or clear a priority override with a reason, cancel a pending promise, and resolve overdue promises.
- **Reports:** aging table per currency, and an authenticated CSV download of open invoices.

## What is not included yet

These are real gaps, not planned polish:

- **Languages:** English only. The spec requires English (US), German, Simplified Chinese, Russian, French and Kiswahili, with locale-aware formatting. Translation files and locale routing are not set up.
- **Dashboard charts:** No Recharts visualisations. The backend has no collection-trend, forecast, or payment-method endpoints yet, and charts would otherwise show invented data.
- **Other pages from the spec:** Team, Reconciliation, Notifications, Integrations, Billing and Subscription, Settings, and global search.
- **Invoice editing, voiding, line items, taxes, discounts, attachments, PDF generation, and public payment pages.**
- **Payment methods:** Only manual confirmation is wired up. The Paystack webhook is server-side and has no UI.
- **Mobile navigation:** The sidebar is desktop-first and does not collapse on small screens.
- **Tests:** No automated frontend tests. The project is verified by TypeScript typechecking and a production build only. Click-through testing in a browser has not been done.
- **Token storage:** Supabase keeps the session in browser storage. Review this against your security requirements before launch.

## Run locally

Start the backend first (see the backend README), then:

```bash
npm install
cp .env.example .env.local   # fill in the Supabase URL and anon key
npm run dev                  # http://localhost:3000
```

Set `CORS_ORIGINS=["http://localhost:3000"]` in the backend `.env` so the browser can call the API.

## Build

```bash
npm run typecheck
npm run build
npm start
```
