"use client";

import { Badge } from "@/components/ui/badge";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { PageHeader } from "@/components/workspace/page-header";
import { useSession } from "@/features/auth/session";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 py-4 sm:grid-cols-[180px_1fr] sm:gap-6">
      <dt className="text-[13px] text-fg-muted">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

export default function SettingsPage() {
  const { data } = useSession();
  if (!data) return null;
  const { user, workspace } = data;
  return (
    <>
      <PageHeader title="Settings" />
      <div className="max-w-3xl px-6 py-4">
        <section aria-labelledby="account">
          <h2 id="account" className="text-[13px] font-medium text-fg-subtle uppercase tracking-wide">
            Account
          </h2>
          <dl className="mt-2 divide-y divide-border border-y border-border">
            <Row label="Name">{user.display_name ?? <span className="text-fg-subtle">Not set</span>}</Row>
            <Row label="Email">
              <span className="mr-2">{user.email}</span>
              {user.email_verified ? (
                <Badge tone="success">verified</Badge>
              ) : (
                <Badge tone="warning">unverified · verification in Phase 4</Badge>
              )}
            </Row>
            <Row label="Workspace">{workspace.name}</Row>
            <Row label="Member since">
              <time dateTime={user.created_at}>
                {new Date(user.created_at).toLocaleDateString(undefined, { dateStyle: "long" })}
              </time>
            </Row>
          </dl>
        </section>
        <section aria-labelledby="appearance" className="mt-10">
          <h2 id="appearance" className="text-[13px] font-medium text-fg-subtle uppercase tracking-wide">
            Appearance
          </h2>
          <div className="mt-4">
            <ThemeToggle />
          </div>
        </section>
        <section aria-labelledby="privacy" className="mt-10">
          <h2 id="privacy" className="text-[13px] font-medium text-fg-subtle uppercase tracking-wide">
            Privacy
          </h2>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-fg-muted">
            Text you type in the editor is sent to Compresso&apos;s server to be tokenized and is not stored. Choosing a Claude model sends it to Anthropic for counting, only after you ask. Retention
            settings, content deletion and account deletion arrive with saved history (Phases 3–4).
          </p>
        </section>
      </div>
    </>
  );
}
