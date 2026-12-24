"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";

import { usePublicPlans } from "./api";

function limitText(n: number | null | undefined): string {
  return n == null ? "No limit" : n.toLocaleString();
}

export function Pricing() {
  const plans = usePublicPlans();
  if (plans.isPending) return <Spinner className="size-5" />;
  if (plans.isError) return <p className="text-sm text-danger">Couldn&apos;t load plans. Try again later.</p>;
  const { plans: list, metrics, billing_configured, signup_mode } = plans.data;

  return (
    <>
      {!billing_configured ? (
        <div className="max-w-2xl rounded-lg border border-accent/30 bg-accent/5 p-4 text-sm leading-relaxed text-fg-muted">
          <p className="font-medium text-fg">Free during the beta.</p>
          <p className="mt-1">
            Payments aren&apos;t set up on this server yet, so there is nothing to buy and no card is needed. Every new
            account starts on Free. Higher limits are assigned by the people who run this server: ask through{" "}
            <Link href="/support" className="text-fg underline-offset-4 hover:underline">
              Support
            </Link>
            . When paid plans arrive, their prices will be shown here before anything is charged.
          </p>
        </div>
      ) : null}

      <div className="mt-8 grid gap-4 md:grid-cols-2">
        {list.map((p) => (
          <section
            key={p.id}
            aria-labelledby={`plan-${p.id}`}
            className="rounded-lg border border-border bg-surface p-6"
          >
            <div className="flex items-center justify-between gap-3">
              <h2 id={`plan-${p.id}`} className="text-lg font-semibold">
                {p.name}
              </h2>
              {p.id === "free" ? <Badge tone="success">every new account</Badge> : <Badge>assigned on request</Badge>}
            </div>
            <p className="mt-1 text-sm text-fg-muted">{p.description}</p>
            <p className="mt-4 font-mono text-2xl">{p.id === "free" ? "$0" : "Not for sale yet"}</p>
            <table className="mt-5 w-full text-[13px]" aria-label={`${p.name} limits per month`}>
              <tbody>
                {metrics.map((m) => (
                  <tr key={m.id} className="border-b border-border last:border-0">
                    <th scope="row" className="py-1.5 text-left font-normal text-fg-muted">
                      {m.label}
                    </th>
                    <td className="py-1.5 text-right font-mono tabular-nums">{limitText(p.limits[m.id])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        ))}
      </div>

      <div className="mt-8 max-w-2xl text-[13px] leading-relaxed text-fg-muted">
        <p>
          Limits are per workspace per calendar month (UTC) and reset on the 1st. Claude rewrites and meaning reviews
          made with your own Anthropic key don&apos;t count against the Claude limit: Anthropic bills you for those.
          Rule-based optimization and OpenAI, Gemini and Llama token counts run on Compresso&apos;s servers.
        </p>
        <div className="mt-6">
          <Link href="/signup" className={buttonClasses("primary")}>
            {signup_mode === "invite" ? "Sign up with an invitation" : "Create a free account"}
          </Link>
        </div>
      </div>
    </>
  );
}
