"use client";

import Link from "next/link";

import { buttonClasses } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { formatPct, formatUsd } from "@/features/pricing/cost";
import { CountKindBadge } from "@/features/tokens/count-kind";
import { ApiError } from "@/lib/api";

import { useHistory, useHistorySummary } from "./api";
import { formatWhen, reduction } from "./verdict";

function Metric({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="rounded-md border border-border bg-surface px-4 py-3">
      <dt className="text-[12px] text-fg-subtle">{label}</dt>
      <dd className="mt-1 font-mono text-xl tabular-nums">{value}</dd>
      {hint ? <p className="mt-1 text-[11px] text-fg-subtle">{hint}</p> : null}
    </div>
  );
}

export function OverviewMetrics() {
  const summary = useHistorySummary();
  const recent = useHistory(0);

  if (summary.isPending) {
    return (
      <div className="m-6">
        <Spinner className="size-4" />
      </div>
    );
  }
  if (summary.isError) {
    return (
      <p className="m-6 text-sm text-danger">
        {summary.error instanceof ApiError ? summary.error.message : "Couldn't load your metrics."}
      </p>
    );
  }
  const s = summary.data;
  if (s.runs === 0) {
    return (
      <section className="mx-6 my-8 max-w-xl">
        <h2 className="font-medium">No saved optimizations yet</h2>
        <p className="mt-2 text-sm leading-relaxed text-fg-muted">
          Average reduction, tokens saved per model and input cost saved are calculated from the results you save.
          Optimize some text, then press Save in the Optimized pane.
        </p>
        <div className="mt-5 flex gap-2">
          <Link href="/workspace/text" className={buttonClasses("secondary", "sm")}>
            Optimize text
          </Link>
          <Link href="/workspace/prompt" className={buttonClasses("secondary", "sm")}>
            Optimize a prompt
          </Link>
        </div>
      </section>
    );
  }

  return (
    <div className="mx-6 my-6 max-w-4xl">
      <dl className="grid gap-3 sm:grid-cols-3">
        <Metric label="Saved results" value={s.runs.toLocaleString()} hint={s.last_run_at ? `Last: ${formatWhen(s.last_run_at)}` : undefined} />
        <Metric
          label="Average reduction"
          value={s.average_reduction_pct != null ? formatPct(s.average_reduction_pct) : "—"}
          hint={`Across ${s.measured_runs} counted ${s.measured_runs === 1 ? "result" : "results"}`}
        />
        <Metric
          label="Input cost saved"
          value={formatUsd(s.input_cost_saved)}
          hint={
            s.runs_without_price
              ? `Each result sent once, at list prices. ${s.runs_without_price} without a listed price not included.`
              : "Each result sent once, at list prices."
          }
        />
      </dl>

      <h2 className="mt-8 text-[11px] font-medium tracking-wide text-fg-subtle uppercase">By model</h2>
      <p className="mt-1 text-[12px] text-fg-subtle">Token totals are per model: each tokenizer counts differently.</p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[520px] text-[13px]">
          <thead>
            <tr className="text-left text-[11px] text-fg-subtle">
              <th className="pb-2 font-medium">Model</th>
              <th className="pb-2 text-right font-medium">Results</th>
              <th className="pb-2 text-right font-medium">Tokens</th>
              <th className="pb-2 text-right font-medium">Saved</th>
              <th className="pb-2 text-right font-medium">Input cost saved</th>
            </tr>
          </thead>
          <tbody>
            {s.by_model.map((m) => (
              <tr key={m.model_id} className="border-t border-border">
                <td className="py-2">
                  <span className="mr-2">{m.model_id}</span>
                  <CountKindBadge kind={m.count_kind} />
                </td>
                <td className="py-2 text-right font-mono tabular-nums">{m.runs}</td>
                <td className="py-2 text-right font-mono tabular-nums">
                  {m.original_tokens ? `${m.original_tokens.toLocaleString()} → ${m.optimized_tokens.toLocaleString()}` : "not counted"}
                </td>
                <td className="py-2 text-right font-mono text-success tabular-nums">{m.tokens_saved.toLocaleString()}</td>
                <td className="py-2 text-right font-mono tabular-nums">
                  {m.input_cost_saved != null ? formatUsd(m.input_cost_saved) : <span className="text-fg-subtle">no listed price</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {recent.data?.items.length ? (
        <>
          <div className="mt-8 flex items-center justify-between">
            <h2 className="text-[11px] font-medium tracking-wide text-fg-subtle uppercase">Recent</h2>
            <Link href="/workspace/history" className="text-[12px] text-accent hover:underline">
              All history
            </Link>
          </div>
          <ul className="mt-2 divide-y divide-border border-y border-border">
            {recent.data.items.slice(0, 5).map((run) => {
              const pct = reduction(run);
              return (
                <li key={run.id} className="flex items-center gap-4 py-2.5 text-[13px]">
                  <span className="min-w-0 flex-1 truncate">{run.title}</span>
                  <span className="text-[12px] text-fg-muted">{run.model_id}</span>
                  <span className="w-16 text-right font-mono text-success tabular-nums">{pct != null ? `−${formatPct(pct)}` : "—"}</span>
                </li>
              );
            })}
          </ul>
        </>
      ) : null}
    </div>
  );
}
