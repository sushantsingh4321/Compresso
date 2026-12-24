"use client";

import type { CheckOut, RouteStatsOut } from "@compresso/shared-contracts";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Segmented } from "@/components/ui/segmented";
import { Spinner } from "@/components/ui/spinner";
import { formatWhen } from "@/features/history/verdict";
import { ApiError } from "@/lib/api";

import { useErrorGroups, useHealth } from "./api";

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

function Heading({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <h2 id={id} className="text-[13px] font-medium tracking-wide text-fg-subtle uppercase">
      {children}
    </h2>
  );
}

const CHECK_LABEL: Record<string, string> = {
  database: "Database",
  redis: "Shared rate-limit store (Redis)",
  anthropic: "Server Anthropic key",
  error_tracking: "External error tracking",
};

const CHECK_TONE = { ok: "success", unavailable: "danger", not_configured: "neutral" } as const;
const CHECK_TEXT = { ok: "OK", unavailable: "Unavailable", not_configured: "Not configured" } as const;

function Check({ check }: { check: CheckOut }) {
  return (
    <li className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b border-border py-2 text-[13px]">
      <span className="w-60">{CHECK_LABEL[check.name] ?? check.name}</span>
      <Badge tone={CHECK_TONE[check.status]}>{CHECK_TEXT[check.status]}</Badge>
      {check.detail ? <span className="text-fg-muted">{check.detail}</span> : null}
    </li>
  );
}

function ms(value: number | null): string {
  return value === null ? "—" : `${value < 10 ? value.toFixed(1) : Math.round(value)} ms`;
}

function RouteRow({ row, strong }: { row: RouteStatsOut; strong?: boolean }) {
  return (
    <tr className={strong ? "font-medium text-fg" : undefined}>
      <td className="py-1.5 pr-4 font-mono text-[12px]">{row.route}</td>
      <td className="py-1.5 pr-4 text-right tabular-nums">{row.requests.toLocaleString()}</td>
      <td className="py-1.5 pr-4 text-right tabular-nums">{row.client_errors.toLocaleString()}</td>
      <td className={`py-1.5 pr-4 text-right tabular-nums ${row.server_errors ? "text-danger" : ""}`}>
        {row.server_errors.toLocaleString()}
      </td>
      <td className="py-1.5 pr-4 text-right tabular-nums">{ms(row.p50_ms)}</td>
      <td className="py-1.5 text-right tabular-nums">{ms(row.p95_ms)}</td>
    </tr>
  );
}

function Health() {
  const health = useHealth();
  return (
    <section aria-labelledby="health">
      <Heading id="health">Health</Heading>
      {health.isPending ? <Spinner className="mt-3" /> : null}
      {health.isError ? <p className="mt-3 text-sm text-danger">{errorText(health.error)}</p> : null}
      {health.data ? (
        <>
          <p className="mt-2 text-[13px] text-fg-muted">
            Version {health.data.version} · {health.data.environment} · process started{" "}
            {formatWhen(health.data.started_at)}
          </p>
          <ul className="mt-3" aria-label="Checks">
            {health.data.checks.map((c) => (
              <Check key={c.name} check={c} />
            ))}
          </ul>
          <h3 className="mt-6 text-sm font-medium">Requests, last {health.data.window_minutes} minutes</h3>
          <p className="mt-1 max-w-2xl text-[12px] text-fg-subtle">
            Counted in memory by the API process that answered this page: with several replicas each shows its own
            traffic, and a restart clears it. Latency is the median and 95th percentile of recent requests.
          </p>
          {health.data.total.requests === 0 ? (
            <p className="mt-3 text-sm text-fg-muted">No requests recorded yet.</p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-[13px]" aria-label="Requests by route">
                <thead className="text-left text-[12px] text-fg-subtle">
                  <tr>
                    <th className="pb-1.5 font-normal">Route</th>
                    <th className="pb-1.5 text-right font-normal">Requests</th>
                    <th className="pb-1.5 text-right font-normal">4xx</th>
                    <th className="pb-1.5 text-right font-normal">5xx</th>
                    <th className="pb-1.5 text-right font-normal">Median</th>
                    <th className="pb-1.5 text-right font-normal">p95</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  <RouteRow row={health.data.total} strong />
                  {health.data.routes.slice(0, 15).map((r) => (
                    <RouteRow key={r.route} row={r} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      ) : null}
    </section>
  );
}

const PERIODS = [
  { value: "1", label: "24 hours" },
  { value: "7", label: "7 days" },
  { value: "30", label: "30 days" },
] as const;

function Errors() {
  const [days, setDays] = useState<"1" | "7" | "30">("7");
  const errors = useErrorGroups(Number(days));
  return (
    <section aria-labelledby="errors" className="mt-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Heading id="errors">Errors</Heading>
        <Segmented label="Period" options={PERIODS} value={days} onChange={setDays} />
      </div>
      <p className="mt-2 max-w-2xl text-[12px] text-fg-subtle">
        Server errors (500) and errors reported by browsers, grouped. Server records hold where in the code the error
        happened, never its message or request content. No external error-tracking service is connected.
      </p>
      {errors.isPending ? <Spinner className="mt-3" /> : null}
      {errors.isError ? <p className="mt-3 text-sm text-danger">{errorText(errors.error)}</p> : null}
      {errors.data && errors.data.groups.length === 0 ? (
        <p className="mt-3 text-sm text-fg-muted">No errors recorded in this period.</p>
      ) : null}
      {errors.data && errors.data.groups.length > 0 ? (
        <ul className="mt-3 space-y-2" aria-label="Error groups">
          {errors.data.groups.map((g) => (
            <li key={g.fingerprint} className="rounded-md border border-border px-3 py-2.5 text-[13px]">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <Badge tone={g.source === "api" ? "danger" : "warning"}>{g.source === "api" ? "Server" : "Browser"}</Badge>
                <span className="font-medium">{g.kind}</span>
                <span className="font-mono text-[12px] text-fg-muted">{g.route}</span>
              </div>
              <p className="mt-1 font-mono text-[12px] break-all text-fg-muted">{g.message}</p>
              <p className="mt-1 text-[12px] text-fg-subtle">
                {g.events.toLocaleString()} {g.events === 1 ? "time" : "times"} · {g.users}{" "}
                {g.users === 1 ? "account" : "accounts"} · first {formatWhen(g.first_seen)} · last {formatWhen(g.last_seen)}
                {g.last_request_id ? (
                  <>
                    {" "}
                    · request <span className="font-mono">{g.last_request_id.slice(0, 12)}</span>
                  </>
                ) : null}
                {g.last_release ? <> · release {g.last_release}</> : null}
              </p>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

export function OperationsAdmin() {
  return (
    <>
      <Health />
      <Errors />
    </>
  );
}
