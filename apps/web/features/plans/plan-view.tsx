"use client";

import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

import { usePlan } from "./api";

function Meter({ label, used, limit }: { label: string; used: number; limit: number | null }) {
  const ratio = limit ? Math.min(1, used / limit) : 0;
  const tone = ratio >= 1 ? "bg-danger" : ratio >= 0.8 ? "bg-warning" : "bg-accent";
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3 text-[13px]">
        <span>{label}</span>
        <span className="font-mono tabular-nums text-fg-muted">
          {used.toLocaleString()} / {limit == null ? "no limit" : limit.toLocaleString()}
        </span>
      </div>
      {limit != null ? (
        <div
          role="meter"
          aria-label={label}
          aria-valuemin={0}
          aria-valuemax={limit}
          aria-valuenow={used}
          className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-surface-3"
        >
          <div className={cn("h-full rounded-full", tone)} style={{ width: `${ratio * 100}%` }} />
        </div>
      ) : null}
    </div>
  );
}

export function PlanView() {
  const plan = usePlan();
  if (plan.isPending) {
    return (
      <div className="p-6">
        <Spinner className="size-4" />
      </div>
    );
  }
  if (plan.isError) {
    return (
      <p className="p-6 text-sm text-danger">
        {plan.error instanceof ApiError ? plan.error.message : "Couldn't load your plan."}
      </p>
    );
  }
  const p = plan.data;
  const resets = new Date(p.resets_at).toLocaleDateString(undefined, { dateStyle: "long", timeZone: "UTC" });
  const labels = Object.fromEntries(p.meters.map((m) => [m.metric, m.label]));

  return (
    <div className="max-w-4xl px-6 py-6">
      <section aria-labelledby="current">
        <div className="flex flex-wrap items-center gap-2">
          <h2 id="current" className="text-lg font-semibold">
            {p.plan.name} plan
          </h2>
          <Badge tone="accent">current</Badge>
        </div>
        <p className="mt-1 text-sm text-fg-muted">{p.plan.description}</p>
        <p className="mt-3 text-[13px] text-fg-muted">
          Usage for {p.period} (UTC). Limits reset on {resets}. Each request counts once; text length doesn&apos;t
          change the count.
        </p>
        <div className="mt-5 grid gap-5 sm:grid-cols-2">
          {p.meters.map((m) => (
            <Meter key={m.metric} label={m.label} used={m.used} limit={m.limit} />
          ))}
        </div>
      </section>

      <section aria-labelledby="plans" className="mt-12">
        <h2 id="plans" className="text-[13px] font-medium tracking-wide text-fg-subtle uppercase">
          Plans
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-[13px]" aria-label="Plan limits per month">
            <thead className="text-left text-[12px] text-fg-subtle">
              <tr className="border-b border-border">
                <th className="py-2 pr-4 font-normal">Per month</th>
                {p.plans.map((x) => (
                  <th key={x.id} className="py-2 pr-4 text-right font-normal">
                    {x.name}
                    {x.id === p.plan.id ? " (current)" : ""}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.keys(p.plan.limits).map((metric) => (
                <tr key={metric} className="border-b border-border">
                  <td className="py-1.5 pr-4">{labels[metric] ?? metric}</td>
                  {p.plans.map((x) => {
                    const v = x.limits[metric];
                    return (
                      <td key={x.id} className="py-1.5 pr-4 text-right font-mono tabular-nums">
                        {v == null ? "no limit" : v.toLocaleString()}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!p.billing_configured ? (
          <p className="mt-4 max-w-2xl text-[13px] leading-relaxed text-fg-muted">
            Payments are not set up on this server, so there are no prices and no upgrade button. An administrator of
            this Compresso server can change a workspace&apos;s plan.
          </p>
        ) : null}
      </section>
    </div>
  );
}
