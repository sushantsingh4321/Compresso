import type { Metadata } from "next";
import Link from "next/link";

import { SupportEmail } from "@/features/site/contact";

export const metadata: Metadata = { title: "Support" };

const linkClass = "text-fg underline-offset-4 hover:underline";

export default function SupportPage() {
  return (
    <div className="mx-auto max-w-3xl px-6 py-16 text-[15px] leading-7 text-fg-muted">
      <h1 className="text-3xl font-semibold tracking-tight text-fg">Support</h1>
      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <section className="rounded-lg border border-border p-5">
          <h2 className="font-semibold text-fg">Read the docs</h2>
          <p className="mt-1 text-sm">
            Guides for optimization levels, verification, the API, and{" "}
            <Link href="/docs/troubleshooting" className={linkClass}>
              troubleshooting
            </Link>{" "}
            with every error code.
          </p>
          <Link href="/docs" className={`${linkClass} mt-3 inline-block text-sm`}>
            Documentation →
          </Link>
        </section>
        <section className="rounded-lg border border-border p-5">
          <h2 className="font-semibold text-fg">Tell us in the app</h2>
          <p className="mt-1 text-sm">
            Signed in, use <span className="text-fg">Send feedback</span> in the sidebar for bugs and ideas, or rate a
            result under its optimized text. It reaches the team with the page you were on.
          </p>
        </section>
        <section className="rounded-lg border border-border p-5 sm:col-span-2">
          <h2 className="font-semibold text-fg">Email</h2>
          <p className="mt-1 text-sm">
            <SupportEmail
              fallback={<span>This server hasn&apos;t published a support address; use Send feedback.</span>}
            />
          </p>
          <p className="mt-2 text-sm">
            When something fails, include the <span className="text-fg">reference</span> or{" "}
            <span className="font-mono text-[13px]">request_id</span> shown with the error: it lets us find exactly what
            happened. Never send passwords or API keys.
          </p>
        </section>
      </div>
      <p className="mt-8 text-sm">
        Compresso is in beta: there is no guaranteed response time yet. Account and data questions are covered on the{" "}
        <Link href="/privacy" className={linkClass}>
          Privacy
        </Link>{" "}
        page.
      </p>
    </div>
  );
}
