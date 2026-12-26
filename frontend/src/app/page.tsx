import Link from "next/link";
import { LEGAL_CONTACT_EMAIL } from "@/components/legal-layout";

// Replace each URL with your real account before launch.
const SOCIALS = [
  { label: "X", href: "https://x.com/yourhandle" },
  { label: "Discord", href: "https://discord.gg/yourinvite" },
  { label: "Instagram", href: "https://instagram.com/yourhandle" },
  { label: "YouTube", href: "https://youtube.com/@yourchannel" },
];

const FEATURES = [
  {
    title: "See who has paid",
    description: "Expected rent, amounts collected and outstanding balances for every tenant, in one view.",
  },
  {
    title: "Record every payment",
    description: "Log M-Pesa, bank and cash payments against the right tenant, with the transaction code kept on file.",
  },
  {
    title: "Follow up before rent is late",
    description: "Overdue tenants are listed by priority, and promises to pay are tracked until they are kept or missed.",
  },
];

const STEPS = [
  {
    title: "Add your tenants",
    description: "Enter each tenant's unit, monthly rent and the day rent is due.",
  },
  {
    title: "Record payments as they arrive",
    description: "Enter the amount and the M-Pesa or bank reference, and RentPilot updates the tenant's balance.",
  },
  {
    title: "Act on what is outstanding",
    description: "See who is behind and who promised to pay, and follow up from one list.",
  },
];

const FAQS = [
  {
    question: "Do my tenants need an account?",
    answer: "No. Tenants keep paying you the way they do now. RentPilot is for the landlord or property manager.",
  },
  {
    question: "Who can see my tenant records?",
    answer: "Only people you add to your business can see its tenants and payments. Each business's records are kept separate from every other business's.",
  },
  {
    question: "Which currencies are supported?",
    answer: "You set a default currency for your business, and each tenant's rent is recorded in the currency you choose.",
  },
  {
    question: "How do I get started?",
    answer: "Create an account, set up your business, and add your first tenant. It takes a few minutes.",
  },
];

type Tone = "paid" | "partial" | "overdue";

// Example data only. Labelled as a sample wherever it is shown.
const SAMPLE_ROWS: { tenant: string; unit: string; detail: string; status: string; tone: Tone }[] = [
  { tenant: "Tenant A", unit: "A12", detail: "Paid in full", status: "Paid", tone: "paid" },
  { tenant: "Tenant B", unit: "B04", detail: "KES 4,000 still due", status: "Partly paid", tone: "partial" },
  { tenant: "Tenant C", unit: "C07", detail: "KES 18,500 overdue", status: "Overdue", tone: "overdue" },
];

// Each badge carries a text label as well as a colour, so status is clear without relying on colour alone.
const STATUS_STYLES: Record<Tone, string> = {
  paid: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  partial: "bg-amber-50 text-amber-900 ring-amber-200",
  overdue: "bg-red-50 text-red-800 ring-red-200",
};

const STROKE = {
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round",
  strokeLinejoin: "round",
} as const;

function SocialIcon({ name }: { name: string }) {
  const base = { width: 18, height: 18, viewBox: "0 0 24 24", "aria-hidden": true };
  switch (name) {
    case "X":
      return (
        <svg {...base} fill="currentColor">
          <path d="M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z" />
        </svg>
      );
    case "Instagram":
      return (
        <svg {...base} {...STROKE}>
          <rect x="3" y="3" width="18" height="18" rx="5" />
          <circle cx="12" cy="12" r="4" />
          <circle cx="17.5" cy="6.5" r="0.6" fill="currentColor" />
        </svg>
      );
    case "YouTube":
      return (
        <svg {...base} {...STROKE}>
          <rect x="2" y="5" width="20" height="14" rx="4" />
          <path d="M10 9.5v5l4.5-2.5z" fill="currentColor" />
        </svg>
      );
    default:
      return (
        <svg {...base} {...STROKE}>
          <path d="M4 5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H9l-4 3v-3H6a2 2 0 0 1-2-2Z" />
        </svg>
      );
  }
}

function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2.5" aria-label="RentPilot home">
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500 text-lg font-bold text-slate-950">
        R
      </span>
      <span className="text-xl font-semibold tracking-tight text-slate-950">RentPilot</span>
    </Link>
  );
}

function ProductPreview() {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xl shadow-slate-900/5 sm:p-6">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <p className="text-sm font-semibold text-slate-950">Rent collections</p>
          <p className="text-xs text-slate-500">Example data for January</p>
        </div>
        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">Sample</span>
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Summary label="Expected" value="KES 45,500" />
        <Summary label="Collected" value="KES 23,000" />
        <Summary label="Outstanding" value="KES 22,500" />
      </div>

      <ul className="mt-5 divide-y divide-slate-100 border-t border-slate-100">
        {SAMPLE_ROWS.map((row) => (
          <li key={row.unit} className="flex items-center justify-between gap-3 py-3">
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-slate-900">
                {row.tenant} <span className="font-normal text-slate-500">Â· {row.unit}</span>
              </p>
              <p className="text-xs text-slate-500">{row.detail}</p>
            </div>
            <span
              className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${STATUS_STYLES[row.tone]}`}
            >
              {row.status}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Summary({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-slate-50 p-3">
      <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-sm font-semibold text-slate-950">{value}</p>
    </div>
  );
}

export default function Home() {
  return (
    <main className="min-h-screen overflow-hidden bg-emerald-50/50">
      <header className="relative z-10 mx-auto flex max-w-7xl items-center justify-between px-6 py-5 lg:px-10">
        <Logo />
        <nav className="flex items-center gap-3" aria-label="Account">
          <Link href="/login" className="rounded-lg px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100">
            Sign in
          </Link>
          <Link
            href="/login?mode=signup"
            className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-emerald-800"
          >
            Create account
          </Link>
        </nav>
      </header>

      <section className="relative mx-auto max-w-7xl px-6 pb-20 pt-12 sm:pt-20 lg:px-10 lg:pb-28">
        <div className="pointer-events-none absolute -right-32 -top-20 h-96 w-96 rounded-full bg-emerald-100/70 blur-3xl" />
        <div className="relative grid items-center gap-14 lg:grid-cols-[1.05fr_0.95fr]">
          <div className="max-w-xl">
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-emerald-100 bg-emerald-50 px-3 py-1.5 text-sm font-medium text-emerald-800">
              Property management, simplified
            </div>
            <h1 className="text-4xl font-semibold leading-tight tracking-tight text-slate-950 sm:text-5xl">
              Know which tenants have paid.
              <span className="block text-emerald-700">Manage every property with confidence.</span>
            </h1>
            <p className="mt-6 text-lg leading-8 text-slate-600">
              RentPilot shows what each tenant owes, records payments as they arrive, and lists who is behind, so you can
              follow up before rent runs late.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-4">
              <Link
                href="/login?mode=signup"
                className="rounded-lg bg-emerald-700 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-emerald-800"
              >
                Create your account
              </Link>
              <a
                href="#how-it-works"
                className="rounded-lg border border-slate-300 px-6 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-50"
              >
                See how it works
              </a>
            </div>
            <p className="mt-5 text-sm text-slate-500">
              Already have an account?{" "}
              <Link href="/login" className="font-semibold text-emerald-700 hover:underline">
                Sign in
              </Link>
            </p>
          </div>

          <ProductPreview />
        </div>

        <div className="relative mt-20 grid gap-5 border-t border-slate-200 pt-8 md:grid-cols-3">
          {FEATURES.map((feature, index) => (
            <article key={feature.title} className="rounded-2xl border border-slate-200 bg-white/80 p-6 shadow-sm">
              <span className="mb-5 flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-sm font-semibold text-emerald-800">
                0{index + 1}
              </span>
              <h2 className="text-base font-semibold text-slate-900">{feature.title}</h2>
              <p className="mt-2 text-sm leading-6 text-slate-600">{feature.description}</p>
            </article>
          ))}
        </div>
      </section>

      <section id="how-it-works" className="scroll-mt-6 border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-6 py-20 lg:px-10">
          <p className="text-sm font-semibold text-emerald-700">How it works</p>
          <h2 className="mt-2 max-w-2xl text-3xl font-semibold tracking-tight text-slate-950">
            From first tenant to a clear rent list in three steps.
          </h2>
          <ol className="mt-12 grid gap-6 md:grid-cols-3">
            {STEPS.map((step, index) => (
              <li key={step.title} className="rounded-2xl border border-slate-200 bg-white p-6">
                <span className="text-sm font-semibold text-emerald-700">Step {index + 1}</span>
                <h3 className="mt-3 text-base font-semibold text-slate-900">{step.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{step.description}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="border-t border-slate-200">
        <div className="mx-auto grid max-w-7xl gap-12 px-6 py-20 lg:grid-cols-[0.8fr_1.2fr] lg:px-10">
          <div>
            <p className="text-sm font-semibold text-emerald-700">Questions</p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">Before you start</h2>
          </div>
          <dl className="divide-y divide-slate-200 border-y border-slate-200">
            {FAQS.map((faq) => (
              <div key={faq.question} className="py-6">
                <dt className="text-base font-semibold text-slate-900">{faq.question}</dt>
                <dd className="mt-2 text-sm leading-6 text-slate-600">{faq.answer}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="bg-slate-950">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-6 px-6 py-16 sm:flex-row sm:items-center lg:px-10">
          <div>
            <h2 className="text-2xl font-semibold tracking-tight text-white sm:text-3xl">Start with your first tenant.</h2>
            <p className="mt-2 text-sm text-slate-300">Set up takes a few minutes. No tenant needs to sign up.</p>
          </div>
          <Link
            href="/login?mode=signup"
            className="shrink-0 rounded-lg bg-emerald-400 px-6 py-3 text-sm font-semibold text-slate-950 shadow-sm hover:bg-emerald-300"
          >
            Create your account
          </Link>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-6 px-6 py-10 sm:flex-row sm:items-center sm:justify-between lg:px-10">
          <div>
            <p className="font-semibold text-slate-950">RentPilot</p>
            <p className="mt-1 text-sm text-slate-500">Property management made clearer.</p>
          </div>
          <div className="flex flex-col gap-4 sm:items-end">
            <nav className="flex flex-wrap items-center gap-x-6 gap-y-3 text-sm text-slate-600" aria-label="Footer">
              <Link href="/login" className="hover:text-slate-950">
                Sign in
              </Link>
              <Link href="/login?mode=signup" className="hover:text-slate-950">
                Create account
              </Link>
              <Link href="/privacy" className="hover:text-slate-950">
                Privacy
              </Link>
              <Link href="/terms" className="hover:text-slate-950">
                Terms
              </Link>
              <a href={`mailto:${LEGAL_CONTACT_EMAIL}`} className="hover:text-slate-950">
                Contact
              </a>
            </nav>
            <div className="flex items-center gap-2">
              {SOCIALS.map((social) => (
                <a
                  key={social.label}
                  href={social.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={`RentPilot on ${social.label}`}
                  className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-950"
                >
                  <SocialIcon name={social.label} />
                </a>
              ))}
            </div>
          </div>
        </div>
      </footer>
    </main>
  );
}
