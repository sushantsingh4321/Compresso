"use client";

import type { CreatedKeyOut } from "@compresso/shared-contracts";
import { useState, useSyncExternalStore } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { formatWhen } from "@/features/history/verdict";
import { ApiError } from "@/lib/api";

import { KEY_ENDPOINTS, PUBLIC_ENDPOINTS, useCreateKey, useKeys, useRevokeKey, useUsage } from "./api";

function errorText(error: unknown): string | null {
  if (!error) return null;
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

function useOrigin(): string {
  return useSyncExternalStore(
    () => () => {},
    () => window.location.origin,
    () => "",
  );
}

function Heading({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <h2 id={id} className="text-[13px] font-medium tracking-wide text-fg-subtle uppercase">
      {children}
    </h2>
  );
}

function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      size="sm"
      variant="secondary"
      onClick={() =>
        navigator.clipboard.writeText(text).then(
          () => {
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          },
          () => setCopied(false),
        )
      }
    >
      {copied ? "Copied" : label}
    </Button>
  );
}

const EXPIRY = [
  { value: "", label: "Never expires" },
  { value: "30", label: "30 days" },
  { value: "90", label: "90 days" },
  { value: "365", label: "1 year" },
];

function Keys({ onCreated }: { onCreated: (key: CreatedKeyOut) => void }) {
  const keys = useKeys();
  const create = useCreateKey();
  const revoke = useRevokeKey();
  const [confirm, setConfirm] = useState<string | null>(null);

  return (
    <section aria-labelledby="keys" className="mt-10">
      <Heading id="keys">API keys</Heading>
      <form
        className="mt-3 flex flex-wrap items-end gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const data = new FormData(form);
          const name = String(data.get("name") ?? "").trim();
          const days = String(data.get("expires") ?? "");
          if (!name) return;
          create.mutate(
            { name, expires_in_days: days ? Number(days) : null },
            {
              onSuccess: (key) => {
                form.reset();
                onCreated(key);
              },
            },
          );
        }}
      >
        <div className="w-64 min-w-0">
          <TextField name="name" label="Key name" placeholder="Build server" maxLength={80} required className="w-full" />
        </div>
        <label className="flex flex-col gap-1.5 text-[13px] font-medium text-fg-muted">
          Expiry
          <select name="expires" className="h-9 rounded-md border border-border bg-surface px-2 text-sm text-fg">
            {EXPIRY.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <Button type="submit" variant="primary" loading={create.isPending}>
          Create key
        </Button>
      </form>
      {create.isError ? <p className="mt-2 text-[13px] text-danger">{errorText(create.error)}</p> : null}

      {keys.isPending ? (
        <Spinner className="mt-4 size-4" />
      ) : keys.isError ? (
        <p className="mt-4 text-sm text-danger">{errorText(keys.error)}</p>
      ) : keys.data.items.length === 0 ? (
        <p className="mt-4 text-sm text-fg-muted">No keys yet.</p>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-[13px]" aria-label="API keys">
            <thead className="text-left text-[12px] text-fg-subtle">
              <tr className="border-b border-border">
                <th className="py-2 pr-4 font-normal">Name</th>
                <th className="py-2 pr-4 font-normal">Key</th>
                <th className="py-2 pr-4 font-normal">Status</th>
                <th className="py-2 pr-4 font-normal">Last used</th>
                <th className="py-2 pr-4 font-normal">Expires</th>
                <th className="py-2 font-normal">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {keys.data.items.map((k) => (
                <tr key={k.id} className="border-b border-border">
                  <td className="py-2 pr-4">{k.name}</td>
                  <td className="py-2 pr-4 font-mono text-[12px] text-fg-muted">{k.prefix}…</td>
                  <td className="py-2 pr-4">
                    <Badge tone={k.status === "active" ? "success" : k.status === "expired" ? "warning" : "neutral"}>{k.status}</Badge>
                  </td>
                  <td className="py-2 pr-4 text-fg-muted">{k.last_used_at ? formatWhen(k.last_used_at) : "never"}</td>
                  <td className="py-2 pr-4 text-fg-muted">
                    {k.expires_at ? new Date(k.expires_at).toLocaleDateString(undefined, { dateStyle: "medium" }) : "never"}
                  </td>
                  <td className="py-2 text-right">
                    {k.status !== "active" ? null : confirm === k.id ? (
                      <span className="inline-flex gap-1.5">
                        <Button size="sm" variant="danger" loading={revoke.isPending} onClick={() => revoke.mutate(k.id, { onSuccess: () => setConfirm(null) })}>
                          Revoke {k.name}
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => setConfirm(null)}>
                          Cancel
                        </Button>
                      </span>
                    ) : (
                      <Button size="sm" variant="ghost" onClick={() => setConfirm(k.id)}>
                        Revoke
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-[12px] text-fg-subtle">Up to {keys.data.max_active} active keys per workspace.</p>
        </div>
      )}
    </section>
  );
}

function NewKey({ created, onDismiss }: { created: CreatedKeyOut; onDismiss: () => void }) {
  return (
    <div role="status" className="mt-6 rounded-md border border-warning/40 p-4">
      <p className="text-sm font-medium">Copy your new key now</p>
      <p className="mt-1 text-[13px] text-fg-muted">
        Compresso stores only a hash of it, so this is the only time it is shown. If you lose it, revoke it and create
        another.
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <code data-testid="new-key" className="rounded-sm border border-border bg-surface px-2 py-1 font-mono text-[12px] break-all">
          {created.secret}
        </code>
        <CopyButton text={created.secret} />
        <Button size="sm" variant="ghost" onClick={onDismiss}>
          I&apos;ve stored it
        </Button>
      </div>
    </div>
  );
}

function Quickstart({ secret }: { secret: string | null }) {
  const origin = useOrigin();
  const curl = [
    `curl ${origin || "https://<your Compresso host>"}/api/v1/optimize/text \\`,
    `  -H "Authorization: Bearer ${secret ?? "$COMPRESSO_API_KEY"}" \\`,
    `  -H "Content-Type: application/json" \\`,
    `  -d '{"text": "In order to plan, we met prior to the launch.", "model": "gpt-4o", "level": "balanced", "use_llm": false}'`,
  ].join("\n");
  return (
    <section aria-labelledby="quickstart">
      <Heading id="quickstart">Quickstart</Heading>
      <p className="mt-3 max-w-2xl text-sm leading-relaxed text-fg-muted">
        Send a key in the <code className="font-mono text-[12px]">Authorization</code> header. Requests count against
        your account&apos;s limits and a per-key limit; only the method, route, status, duration and body size of each
        request are recorded, never its text.
      </p>
      <div className="mt-3 flex items-start gap-2">
        <pre className="min-w-0 flex-1 overflow-x-auto rounded-md border border-border bg-surface p-3 font-mono text-[12px] leading-5">{curl}</pre>
        <CopyButton text={curl} />
      </div>
      <table className="mt-4 w-full max-w-2xl text-[13px]" aria-label="Endpoints that accept an API key">
        <tbody>
          {KEY_ENDPOINTS.map((e) => (
            <tr key={e.path} className="border-b border-border">
              <td className="py-1.5 pr-4 font-mono text-[12px]">
                {e.method} {e.path}
              </td>
              <td className="py-1.5 text-fg-muted">{e.what}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[12px] text-fg-subtle">
        No key needed: {PUBLIC_ENDPOINTS.join(", ")}. Full schemas:{" "}
        <a href="/api/docs" className="text-fg underline underline-offset-4">
          /api/docs
        </a>
        .
      </p>
    </section>
  );
}

function Usage() {
  const [days, setDays] = useState(30);
  const usage = useUsage(days);
  return (
    <section aria-labelledby="usage" className="mt-10">
      <div className="flex items-center gap-3">
        <Heading id="usage">Usage</Heading>
        <select
          aria-label="Usage period"
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="h-7 rounded-md border border-border bg-surface px-2 text-[12px] text-fg"
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>
      {usage.isPending ? (
        <Spinner className="mt-4 size-4" />
      ) : usage.isError ? (
        <p className="mt-4 text-sm text-danger">{errorText(usage.error)}</p>
      ) : usage.data.requests === 0 ? (
        <p className="mt-4 text-sm text-fg-muted">No API-key requests in the last {days} days.</p>
      ) : (
        <>
          <dl className="mt-4 grid max-w-xl grid-cols-3 gap-4 text-[13px]">
            <div>
              <dt className="text-fg-subtle">Requests</dt>
              <dd data-testid="usage-requests" className="mt-0.5 font-mono text-lg tabular-nums">
                {usage.data.requests.toLocaleString()}
              </dd>
            </div>
            <div>
              <dt className="text-fg-subtle">Errors (4xx/5xx)</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">{usage.data.errors.toLocaleString()}</dd>
            </div>
            <div>
              <dt className="text-fg-subtle">Rate limited</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">{usage.data.rate_limited.toLocaleString()}</dd>
            </div>
          </dl>
          <div className="mt-6 grid gap-8 xl:grid-cols-2">
            <table className="w-full text-[13px]" aria-label="Usage by endpoint">
              <thead className="text-left text-[12px] text-fg-subtle">
                <tr className="border-b border-border">
                  <th className="py-2 pr-4 font-normal">Endpoint</th>
                  <th className="py-2 pr-4 text-right font-normal">Requests</th>
                  <th className="py-2 pr-4 text-right font-normal">Errors</th>
                  <th className="py-2 text-right font-normal">Avg ms</th>
                </tr>
              </thead>
              <tbody>
                {usage.data.by_endpoint.map((e) => (
                  <tr key={e.method + e.endpoint} className="border-b border-border">
                    <td className="py-1.5 pr-4 font-mono text-[12px]">
                      {e.method} {e.endpoint}
                    </td>
                    <td className="py-1.5 pr-4 text-right font-mono tabular-nums">{e.requests.toLocaleString()}</td>
                    <td className="py-1.5 pr-4 text-right font-mono tabular-nums">{e.errors.toLocaleString()}</td>
                    <td className="py-1.5 text-right font-mono tabular-nums">{Math.round(e.average_ms).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <table className="w-full text-[13px]" aria-label="Usage by day">
              <thead className="text-left text-[12px] text-fg-subtle">
                <tr className="border-b border-border">
                  <th className="py-2 pr-4 font-normal">Day (UTC)</th>
                  <th className="py-2 pr-4 text-right font-normal">Requests</th>
                  <th className="py-2 text-right font-normal">Errors</th>
                </tr>
              </thead>
              <tbody>
                {usage.data.by_day
                  .filter((d) => d.requests > 0)
                  .reverse()
                  .map((d) => (
                    <tr key={d.day} className="border-b border-border">
                      <td className="py-1.5 pr-4">{d.day}</td>
                      <td className="py-1.5 pr-4 text-right font-mono tabular-nums">{d.requests.toLocaleString()}</td>
                      <td className="py-1.5 text-right font-mono tabular-nums">{d.errors.toLocaleString()}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          <table className="mt-8 w-full max-w-xl text-[13px]" aria-label="Usage by key">
            <thead className="text-left text-[12px] text-fg-subtle">
              <tr className="border-b border-border">
                <th className="py-2 pr-4 font-normal">Key</th>
                <th className="py-2 pr-4 text-right font-normal">Requests</th>
                <th className="py-2 text-right font-normal">Errors</th>
              </tr>
            </thead>
            <tbody>
              {usage.data.by_key.map((k) => (
                <tr key={k.key_id ?? "deleted"} className="border-b border-border">
                  <td className="py-1.5 pr-4">
                    {k.name ?? "deleted key"} {k.prefix ? <span className="font-mono text-[12px] text-fg-subtle">{k.prefix}…</span> : null}
                  </td>
                  <td className="py-1.5 pr-4 text-right font-mono tabular-nums">{k.requests.toLocaleString()}</td>
                  <td className="py-1.5 text-right font-mono tabular-nums">{k.errors.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}

export function DeveloperView() {
  const [created, setCreated] = useState<CreatedKeyOut | null>(null);
  return (
    <div className="max-w-5xl px-6 py-6">
      <Quickstart secret={created?.secret ?? null} />
      {created ? <NewKey created={created} onDismiss={() => setCreated(null)} /> : null}
      <Keys onCreated={setCreated} />
      <Usage />
    </div>
  );
}
