import { LEGAL_CONTACT_EMAIL, LegalLayout } from "@/components/legal-layout";

export const metadata = { title: "Terms of Service · RentPilot" };

const H2 = "text-lg font-semibold text-slate-950";

export default function TermsPage() {
  return (
    <LegalLayout title="Terms of Service" updated="December 25, 2026">
      <section>
        <h2 className={H2}>About RentPilot</h2>
        <p className="mt-2">
          RentPilot is software that helps property owners and managers record tenants, rent, payments and follow-ups. It
          is not a bank, a lender or a party to any rental agreement between a landlord and a tenant.
        </p>
      </section>
      <section>
        <h2 className={H2}>Your account</h2>
        <p className="mt-2">
          You must give accurate information when you create an account and keep your sign-in details secure. You are
          responsible for activity under your account.
        </p>
      </section>
      <section>
        <h2 className={H2}>Your content</h2>
        <p className="mt-2">
          You are responsible for the information you enter, including tenant details. You must have the right to enter
          it and must comply with the data protection law that applies to you.
        </p>
      </section>
      <section>
        <h2 className={H2}>Payments</h2>
        <p className="mt-2">
          RentPilot records payments that you confirm or that a connected payment provider reports. Payments made through
          third-party providers are also subject to those providers' terms. RentPilot does not guarantee that a tenant will
          pay.
        </p>
      </section>
      <section>
        <h2 className={H2}>Acceptable use</h2>
        <p className="mt-2">
          Do not use RentPilot to break the law, to attempt unauthorised access to other accounts or businesses, or to
          interfere with the service.
        </p>
      </section>
      <section>
        <h2 className={H2}>Availability</h2>
        <p className="mt-2">
          We work to keep RentPilot available, but the service may be interrupted, and we may change or discontinue
          features. We will tell you about significant changes in advance where we can.
        </p>
      </section>
      <section>
        <h2 className={H2}>Liability</h2>
        <p className="mt-2">
          To the extent the law allows, RentPilot is provided as is, and we are not liable for indirect losses, lost rent,
          or losses caused by information that was entered incorrectly.
        </p>
      </section>
      <section>
        <h2 className={H2}>Ending use</h2>
        <p className="mt-2">
          You can stop using RentPilot and delete your account at any time. We may suspend accounts that break these terms.
        </p>
      </section>
      <section>
        <h2 className={H2}>Governing law</h2>
        <p className="mt-2">These terms are governed by the laws of Kenya. Disputes are subject to the courts of Kenya.</p>
      </section>
      <section>
        <h2 className={H2}>Contact</h2>
        <p className="mt-2">
          Questions about these terms:{" "}
          <a href={`mailto:${LEGAL_CONTACT_EMAIL}`} className="font-semibold text-emerald-700 hover:underline">
            {LEGAL_CONTACT_EMAIL}
          </a>
        </p>
      </section>
    </LegalLayout>
  );
}
