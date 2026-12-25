import { LEGAL_CONTACT_EMAIL, LegalLayout } from "@/components/legal-layout";

export const metadata = { title: "Privacy Policy · RentPilot" };

const H2 = "text-lg font-semibold text-slate-950";

export default function PrivacyPage() {
  return (
    <LegalLayout title="Privacy Policy" updated="December 25, 2026">
      <section>
        <h2 className={H2}>Who we are</h2>
        <p className="mt-2">
          RentPilot is operated by Simatra P Corporation, Nairobi, Kenya. This policy explains how we handle personal data
          when you use RentPilot.
        </p>
      </section>
      <section>
        <h2 className={H2}>What we collect</h2>
        <p className="mt-2">
          Account details: your name, email address, and either a password (stored only as a hash) or your Google account
          identifier. Business details: the portfolios, properties and units you add. Tenant details you enter: name, contact
          details, unit, rent and payment history. Payment records: amounts, dates and transaction references you enter, or
          that a payment provider sends us. Technical data: IP address, browser type and server logs, used for security and
          troubleshooting.
        </p>
      </section>
      <section>
        <h2 className={H2}>How we use it</h2>
        <p className="mt-2">
          We use personal data to run RentPilot: to sign you in, store your records, record and reconcile payments, send
          password reset emails, keep the service secure and answer support requests. We do not sell personal data.
        </p>
      </section>
      <section>
        <h2 className={H2}>Who we share it with</h2>
        <p className="mt-2">
          We share data only with service providers that host the platform, store the database, send email, or process
          payments for businesses that connect a payment provider. If you sign in with Google, Google receives the sign-in
          request. Each provider receives only what it needs to do its job.
        </p>
      </section>
      <section>
        <h2 className={H2}>Your responsibilities as a landlord</h2>
        <p className="mt-2">
          When you record tenant information, you are the data controller for that information under the Kenya Data
          Protection Act, 2019. You need a lawful reason to hold it, you should tell your tenants how you use it, and you
          should answer their requests. RentPilot processes that information on your behalf.
        </p>
      </section>
      <section>
        <h2 className={H2}>How long we keep it</h2>
        <p className="mt-2">
          We keep personal data while your account is active. When you delete an account, we remove personal data, except
          financial records that the law requires us to keep, which we keep for the period the law specifies.
        </p>
      </section>
      <section>
        <h2 className={H2}>How we protect it</h2>
        <p className="mt-2">
          Connections use HTTPS, passwords are stored as hashes, and each business's records are visible only to its
          members.
        </p>
      </section>
      <section>
        <h2 className={H2}>Your rights</h2>
        <p className="mt-2">
          You can ask us for a copy of your personal data, ask us to correct it or delete it, object to certain processing,
          and withdraw consent where we rely on it. You can also complain to the Office of the Data Protection
          Commissioner in Kenya.
        </p>
      </section>
      <section>
        <h2 className={H2}>Contact</h2>
        <p className="mt-2">
          For privacy questions or requests, email{" "}
          <a href={`mailto:${LEGAL_CONTACT_EMAIL}`} className="font-semibold text-emerald-700 hover:underline">
            {LEGAL_CONTACT_EMAIL}
          </a>
          .
        </p>
      </section>
    </LegalLayout>
  );
}
