import type { Metadata } from "next";
import Link from "next/link";

import { SupportEmail } from "@/features/site/contact";

export const metadata: Metadata = { title: "Privacy" };

const UPDATED = "24 December 2026";

function H({ children }: { children: React.ReactNode }) {
  return <h2 className="mt-10 text-lg font-semibold tracking-tight">{children}</h2>;
}

export default function PrivacyPage() {
  return (
    <article className="mx-auto max-w-3xl px-6 py-16 text-[15px] leading-7 text-fg-muted [&_li]:mt-1.5 [&_strong]:text-fg [&_ul]:mt-3 [&_ul]:list-disc [&_ul]:pl-5">
      <h1 className="text-3xl font-semibold tracking-tight text-fg">Privacy</h1>
      <p className="mt-2 text-[13px] text-fg-subtle">Last updated {UPDATED}</p>
      <p className="mt-6">
        This page describes what Compresso stores, why, for how long, and who else sees it. It is written from how the
        software actually works; where something depends on how a server is set up, it says so.
      </p>

      <H>Text you type, paste or upload</H>
      <ul>
        <li>
          Text in the editor is sent to Compresso&apos;s server to be tokenized and optimized, and is{" "}
          <strong>not stored</strong>. Uploaded documents are read in memory for their text and discarded.
        </li>
        <li>
          Compresso stores an original and its optimized version <strong>only when you press Save</strong>. You choose
          how long saved results are kept (Settings → Privacy), and can delete them at any time.
        </li>
        <li>Compresso does not use your text to train models, and does not sell or share it for advertising.</li>
      </ul>

      <H>When text goes to Anthropic</H>
      <p className="mt-3">
        Only when you ask for it: choosing a Claude model for token counts, comparing with Claude models, or turning on
        Claude rewrite. The text is then sent to Anthropic&apos;s API, with your own Anthropic key if you added one, or
        else with the server&apos;s key. Anthropic&apos;s handling of that text is governed by its own commercial terms
        and privacy policy. OpenAI, Gemini and Llama token counts are computed on Compresso&apos;s server and nothing is
        sent to those providers.
      </p>

      <H>Your account</H>
      <ul>
        <li>Email address, optional name, and a password hash (Argon2) if you use a password.</li>
        <li>
          If you sign in with Google or GitHub: the provider&apos;s account id, your verified email, name and avatar
          address. Compresso never sees your Google or GitHub password.
        </li>
        <li>Sign-in sessions: when each started and was last used. Only a hash of the session cookie is stored.</li>
        <li>
          Anthropic keys you add are stored encrypted. Only the last four characters are shown again, and the key is
          never included in exports or logs.
        </li>
      </ul>

      <H>Records kept to run the service</H>
      <ul>
        <li>
          <strong>Optimization counts</strong>, for every optimization: model, level, token counts before and after,
          number of edits. Never the text. Kept for 365 days by default, to measure how much Compresso saves.
        </li>
        <li>
          <strong>Monthly usage counters</strong> per feature, to apply plan limits.
        </li>
        <li>
          <strong>Developer API requests</strong>: method, route, status, duration and size, never content. Kept for 90
          days by default.
        </li>
        <li>
          <strong>Errors</strong>: for server errors, the error type and the place in the code; for browser errors, the
          first line of the error message and the page path. Kept for 30 days by default.
        </li>
        <li>
          <strong>Feedback</strong> you send, as written. Texts are attached to a result rating only if you tick the
          box.
        </li>
        <li>
          <strong>Server logs</strong>: one line per request (method, path, status, duration, request id), never bodies,
          cookies or keys.
        </li>
      </ul>

      <H>Who can see it</H>
      <ul>
        <li>
          The administrators of this Compresso server can see account details (email, plan, status, usage counts),
          feedback (including texts you attached) and error records. They do not see your saved results.
        </li>
        <li>
          The service runs on infrastructure chosen by whoever operates this server; the reference deployment uses
          Amazon Web Services in one region, with the database and backups encrypted.
        </li>
      </ul>

      <H>Cookies and browser storage</H>
      <ul>
        <li>
          One sign-in cookie (HttpOnly, not readable by scripts), and a short-lived cookie during Google or GitHub
          sign-in.
        </li>
        <li>
          Your theme, and your editor&apos;s level and model, are kept in your browser&apos;s local storage. The text
          you type is not.
        </li>
        <li>No analytics, advertising or third-party tracking scripts.</li>
      </ul>

      <H>Your choices</H>
      <ul>
        <li>
          <strong>Export</strong> everything stored about you as one JSON file, and <strong>delete your account</strong>{" "}
          and everything it owns, from{" "}
          <Link href="/workspace/settings" className="text-fg underline-offset-4 hover:underline">
            Settings → Privacy
          </Link>
          . Deletion is immediate and permanent; error records you triggered are kept without your account.
        </li>
        <li>Change how long saved results are kept, or delete them one by one.</li>
        <li>Remove your Anthropic key, or a linked Google or GitHub sign-in, at any time.</li>
      </ul>

      <H>Contact</H>
      <p className="mt-3">
        Questions about your data: <SupportEmail fallback={<span>use Send feedback in the app (signed in).</span>} />
      </p>
    </article>
  );
}
