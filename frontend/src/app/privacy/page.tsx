import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy Policy" };

// TODO: fill these in before publishing.
const OPERATOR = "[YOUR NAME]"; // who runs the site
const CONTACT_EMAIL = "[YOUR CONTACT EMAIL]";
const EFFECTIVE_DATE = "[DATE]";
const HOSTING = "[YOUR HOSTING PROVIDER AND REGION]";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export default function PrivacyPage() {
  return (
    <article className="mx-auto max-w-2xl space-y-8 leading-relaxed">
      <header className="space-y-2">
        <h1 className="font-display text-3xl">Privacy Policy</h1>
        <p className="text-sm text-ink-soft">Effective date: {EFFECTIVE_DATE}</p>
      </header>

      <p>
        Talk to Twist is an English pronunciation practice app run by {OPERATOR}. This policy explains
        what data the app uses, why, and what control you have. Questions: {CONTACT_EMAIL}.
      </p>

      <Section title="1. You can use the app without an account">
        <p>
          Practicing as a guest needs no account and no personal details. Guest results are shown to
          you and are not saved.
        </p>
      </Section>

      <Section title="2. What we collect when you create an account">
        <ul className="list-disc space-y-1 pl-5">
          <li>Your email address and display name.</li>
          <li>
            If you use Google sign-in: your Google account identifier, email and name. We ask for
            nothing else from Google, and we never see your Google password.
          </li>
          <li>
            If you use email and password: your password, stored only as a salted hash (Argon2). We
            can’t read it.
          </li>
          <li>
            Practice results for each saved attempt: the exercise, the date, text-match score, speaking
            speed, number of pauses, recognizer confidence, and the words the recognizer did not hear or
            heard differently (and what it heard instead).
          </li>
        </ul>
      </Section>

      <Section title="3. Your voice recordings">
        <p>
          When you submit a recording, it is sent to our server, analyzed by speech recognition running
          on that server, and deleted immediately afterwards. Recordings are not stored, not used to
          train models, and not sent to third-party speech services.
        </p>
      </Section>

      <Section title="4. Cookies">
        <p>
          After you sign in we set one essential cookie that keeps you signed in. During Google sign-in
          a short-lived technical cookie protects the process. We use no advertising or analytics
          cookies.
        </p>
      </Section>

      <Section title="5. How we use data">
        <p>
          To run your account, show your progress, keep the service secure, and prevent abuse. We do not
          sell your data, show ads, or make automated decisions that have legal effects on you.
        </p>
      </Section>

      <Section title="6. Who else can access data">
        <ul className="list-disc space-y-1 pl-5">
          <li>Our hosting provider ({HOSTING}), which stores the data and may keep standard server logs (such as IP address and time of requests) for security.</li>
          <li>Google, only if you choose Google sign-in.</li>
          <li>Authorities, only where the law requires it.</li>
        </ul>
        <p>We do not share your data with anyone else.</p>
      </Section>

      <Section title="7. Keeping and deleting data">
        <p>
          We keep your data until you delete it. In Account you can download your data, clear your
          progress, or delete your account. Deleting removes your account, sign-in methods and all
          progress permanently. Backups, if any, are overwritten within [TODO: number] days.
        </p>
      </Section>

      <Section title="8. Your rights">
        <p>
          You can access your data (Account, Download my data), correct your name, and delete your data
          at any time. Depending on where you live (for example the EU, UK or California) you may have
          additional rights, including to object or to complain to your data protection authority.
          Contact {CONTACT_EMAIL} for any request.
        </p>
      </Section>

      <Section title="9. Security">
        <p>
          We use HTTPS, hashed passwords, and protected session cookies. No system is perfectly secure,
          so we can’t promise absolute security, but we work to protect your data and will tell you if a
          breach affects it.
        </p>
      </Section>

      <Section title="10. Children">
        <p>Accounts are for people aged 16 and over. If you believe a child has an account, contact us and we will delete it.</p>
      </Section>

      <Section title="11. Changes">
        <p>If this policy changes, we will update the date above and, for important changes, notify you in the app.</p>
      </Section>
    </article>
  );
}