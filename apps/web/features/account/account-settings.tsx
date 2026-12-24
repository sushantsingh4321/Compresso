"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ApiError } from "@/lib/api";

import {
  oauthErrorMessage,
  oauthStartUrl,
  useDeleteAccount,
  useOAuthProviders,
  usePrivacy,
  useSetRetention,
  useSignInMethods,
  useUnlink,
} from "./api";

function errorText(error: unknown): string | null {
  if (!error) return null;
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

function Heading({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <h2 id={id} className="text-[13px] font-medium tracking-wide text-fg-subtle uppercase">
      {children}
    </h2>
  );
}

export function SignInMethods() {
  const providers = useOAuthProviders();
  const methods = useSignInMethods();
  const unlink = useUnlink();
  const error = oauthErrorMessage(useSearchParams().get("oauth_error"));
  if (!providers.data || !methods.data) return null;
  const linked = new Map(methods.data.linked.map((l) => [l.provider, l]));

  return (
    <section aria-labelledby="sign-in" className="mt-10">
      <Heading id="sign-in">Sign-in methods</Heading>
      {error ? (
        <p role="alert" className="mt-3 text-[13px] text-danger">
          {error}
        </p>
      ) : null}
      <ul className="mt-2 divide-y divide-border border-y border-border">
        <li className="flex items-center justify-between py-3 text-sm">
          <span>Email and password</span>
          {methods.data.has_password ? <Badge tone="success">on</Badge> : <span className="text-fg-subtle">not set</span>}
        </li>
        {providers.data.providers.map((p) => {
          const link = linked.get(p.id);
          return (
            <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
              <span>
                {p.name}
                {link ? (
                  <span className="ml-2 text-[12px] text-fg-muted">
                    linked {new Date(link.linked_at).toLocaleDateString(undefined, { dateStyle: "medium" })}
                  </span>
                ) : null}
              </span>
              {link ? (
                <Button size="sm" variant="ghost" loading={unlink.isPending && unlink.variables === p.id} onClick={() => unlink.mutate(p.id)}>
                  Unlink
                </Button>
              ) : p.configured ? (
                <a href={oauthStartUrl(p.id, "/workspace/settings")} className="text-[13px] text-fg underline-offset-4 hover:underline">
                  Link {p.name}
                </a>
              ) : (
                <span className="text-[12px] text-fg-subtle">not configured on this server</span>
              )}
            </li>
          );
        })}
      </ul>
      {unlink.isError ? <p className="mt-2 text-[13px] text-danger">{errorText(unlink.error)}</p> : null}
    </section>
  );
}

const RETENTION = [
  { value: "", label: "Keep until I delete them" },
  { value: "7", label: "7 days" },
  { value: "30", label: "30 days" },
  { value: "90", label: "90 days" },
  { value: "365", label: "1 year" },
];

export function PrivacyControls({ email }: { email: string }) {
  const privacy = usePrivacy();
  const retention = useSetRetention();
  const remove = useDeleteAccount();
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [confirmEmail, setConfirmEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState<string | null>(null);

  if (!privacy.data) return null;
  const p = privacy.data;
  const current = p.history_retention_days == null ? "" : String(p.history_retention_days);
  const options = RETENTION.some((o) => o.value === current) ? RETENTION : [...RETENTION, { value: current, label: `${current} days` }];
  const chosen = pending ?? current;
  const shrinking = chosen !== "" && (current === "" || Number(chosen) < Number(current));

  return (
    <section aria-labelledby="privacy" className="mt-10">
      <Heading id="privacy">Privacy</Heading>
      <p className="mt-3 max-w-xl text-sm leading-relaxed text-fg-muted">
        Text you type in the editor is sent to Compresso&apos;s server to be tokenized and optimized, and is not stored.
        Uploaded documents are read for their text and discarded. Compresso stores an original and its result only when
        you press Save. Choosing a Claude model, comparing with Claude models or turning on Claude rewrite sends the
        text to Anthropic, only after you ask. For each optimization Compresso keeps counts, never the text (model,
        level, token counts before and after, number of edits), to measure real savings; by default they are deleted after a year.
        Feedback you send is stored with your account, including texts only if you tick the box to attach them.
      </p>
      <p className="mt-2 text-[13px] text-fg-muted">
        Stored now: {p.saved_runs.toLocaleString()} saved {p.saved_runs === 1 ? "result" : "results"}, {p.projects}{" "}
        {p.projects === 1 ? "project" : "projects"}.
      </p>

      <div className="mt-5 flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1.5 text-[13px] font-medium text-fg-muted">
          Keep saved results
          <select
            value={chosen}
            onChange={(e) => setPending(e.target.value)}
            className="h-9 rounded-md border border-border bg-surface px-2 text-sm text-fg"
          >
            {options.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        {pending != null && pending !== current ? (
          <Button
            size="sm"
            variant={shrinking ? "danger" : "primary"}
            loading={retention.isPending}
            onClick={() => retention.mutate(pending ? Number(pending) : null, { onSuccess: () => setPending(null) })}
          >
            {shrinking ? "Save and delete older results" : "Save"}
          </Button>
        ) : null}
      </div>
      {shrinking && pending != null && pending !== current ? (
        <p className="mt-2 text-[12px] text-warning">Results older than {pending} days are deleted as soon as you save.</p>
      ) : null}
      {retention.isError ? <p className="mt-2 text-[13px] text-danger">{errorText(retention.error)}</p> : null}

      <div className="mt-6">
        <a
          href="/api/v1/account/export"
          download
          className="inline-flex h-8 items-center rounded-md border border-border bg-surface px-3 text-[13px] font-medium hover:bg-surface-2"
        >
          Export my data (JSON)
        </a>
        <p className="mt-1.5 text-[12px] text-fg-subtle">Your account, sign-in history, projects, every saved result with both texts, feedback and optimization counts.</p>
      </div>

      <div className="mt-8 rounded-md border border-danger/30 p-4">
        <h3 className="text-sm font-medium">Delete account</h3>
        <p className="mt-1 text-[13px] text-fg-muted">
          Permanently deletes your account, workspace, projects, saved results and linked sign-in methods. This cannot be
          undone.
        </p>
        {confirming ? (
          <form
            className="mt-4 flex max-w-sm flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              remove.mutate(
                { confirm_email: confirmEmail, password: p.has_password ? password : null },
                { onSuccess: () => router.replace("/") },
              );
            }}
          >
            <TextField label={`Type ${email} to confirm`} autoComplete="off" value={confirmEmail} onChange={(e) => setConfirmEmail(e.target.value)} />
            {p.has_password ? (
              <TextField label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            ) : null}
            {remove.isError ? (
              <p role="alert" className="text-[13px] text-danger">
                {errorText(remove.error)}
              </p>
            ) : null}
            <div className="flex gap-2">
              <Button
                type="submit"
                size="sm"
                variant="danger"
                loading={remove.isPending}
                disabled={confirmEmail.trim().toLowerCase() !== email || (p.has_password && !password)}
              >
                Delete my account
              </Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => setConfirming(false)}>
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <Button size="sm" variant="danger" className="mt-3" onClick={() => setConfirming(true)}>
            Delete account…
          </Button>
        )}
      </div>
    </section>
  );
}
