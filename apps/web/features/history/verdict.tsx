import type { RunSummaryOut } from "@compresso/shared-contracts";

import { Badge } from "@/components/ui/badge";

const VERDICT = {
  passed: { label: "checks passed", tone: "success" },
  warning: { label: "check warnings", tone: "warning" },
  failed: { label: "checks failed", tone: "danger" },
} as const;

export function VerdictBadge({ verdict }: { verdict: RunSummaryOut["verdict"] }) {
  return <Badge tone={VERDICT[verdict].tone}>{VERDICT[verdict].label}</Badge>;
}

export function reduction(run: Pick<RunSummaryOut, "original_tokens" | "optimized_tokens">): number | null {
  if (run.original_tokens == null || run.optimized_tokens == null || run.original_tokens === 0) return null;
  return ((run.original_tokens - run.optimized_tokens) / run.original_tokens) * 100;
}

export function formatWhen(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
