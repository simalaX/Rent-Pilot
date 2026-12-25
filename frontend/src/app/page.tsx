import Link from "next/link";

const FEATURES = [
  {
    title: "Know who has paid",
    description: "See expected rent, collections and outstanding balances across every property.",
  },
  {
    title: "Manage rentals clearly",
    description: "Keep properties, tenants, leases and arrears organized in one workspace.",
  },
  {
    title: "Track every payment",
    description: "Record M-Pesa, bank and cash payments and keep a clear payment history.",
  },
];

function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2.5" aria-label="RentPilot home">
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500 text-lg font-bold text-slate-950">R</span>
      <span className="text-xl font-semibold tracking-tight text-slate-950">RentPilot</span>
    </Link>
  );
}

export default function Home() {
  return (
    <main className="min-h-screen overflow-hidden bg-white">
      <header className="relative z-10 mx-auto flex max-w-7xl items-center justify-between px-6 py-5 lg:px-10">
        <Logo />
        <nav className="flex items-center gap-3" aria-label="Account">
          <Link href="/login" className="rounded-lg px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100">
            Sign in
          </Link>
          <Link
            href="/login?mode=signup"
            className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 shadow-sm hover:bg-emerald-400"
          >
            Create account
          </Link>
        </nav>
      </header>

      <section className="relative mx-auto max-w-7xl px-6 pb-20 pt-16 sm:pt-24 lg:px-10 lg:pb-28">
        <div className="pointer-events-none absolute -right-32 -top-20 h-96 w-96 rounded-full bg-emerald-100/70 blur-3xl" />
        <div className="relative max-w-3xl">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-emerald-100 bg-emerald-50 px-3 py-1.5 text-sm font-medium text-emerald-700">
            Property management, simplified
          </div>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-slate-950 sm:text-6xl">
            Know which tenants have paid.
            <span className="block text-emerald-600">Manage every property with confidence.</span>
          </h1>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-600">
            RentPilot brings rent collection, tenant balances, maintenance and property reports together, so you spend less
            time chasing spreadsheets and more time running your rental business.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-4">
            <Link
              href="/login?mode=signup"
              className="rounded-lg bg-emerald-500 px-6 py-3 text-sm font-semibold text-slate-950 shadow-sm hover:bg-emerald-400"
            >
              Create your account
            </Link>
            <Link href="/login" className="text-sm font-semibold text-slate-700 hover:text-emerald-700">
              Already have an account? Sign in
            </Link>
          </div>
        </div>

        <div className="relative mt-20 grid gap-5 border-t border-slate-200 pt-8 md:grid-cols-3">
          {FEATURES.map((feature, index) => (
            <article key={feature.title} className="rounded-2xl border border-slate-200 bg-white/80 p-6 shadow-sm">
              <span className="mb-5 flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-sm font-semibold text-emerald-700">
                0{index + 1}
              </span>
              <h2 className="text-base font-semibold text-slate-900">{feature.title}</h2>
              <p className="mt-2 text-sm leading-6 text-slate-600">{feature.description}</p>
            </article>
          ))}
        </div>
      </section>

      <footer className="border-t border-slate-200 px-6 py-5 text-center text-sm text-slate-500">
        RentPilot · Property management made clearer.
      </footer>
    </main>
  );
}
