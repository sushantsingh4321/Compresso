"use client";

import type { CompareRow, ModelOut } from "@compresso/shared-contracts";
import { useId, useMemo, useState } from "react";

import { Spinner } from "@/components/ui/spinner";
import { CountKindBadge } from "@/features/tokens/count-kind";
import { useModels } from "@/features/tokens/api";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

import { useCompare } from "./api";
import { formatPct, formatUsd, inputCost, inputRate, parsePrice } from "./cost";

const MAX_REQUESTS = 1_000_000_000;

function defaultModels(models: readonly ModelOut[]): string[] {
  return models.filter((m) => m.availability === "available" && m.count_kind === "exact_local").map((m) => m.id);
}

interface Computed {
  row: CompareRow;
  rate: number | null;
  rateSource: "listed" | "custom" | null;
  before: number | null;
  after: number | null;
}

/**
 * Token counts of the original and optimized text for every model, and what sending the
 * prompt costs per month at each model's listed input price (or a price you enter).
 */
export function CostComparison({ original, optimized }: { original: string; optimized: string }) {
  const id = useId();
  const modelsQuery = useModels();
  const models = useMemo(() => modelsQuery.data?.models ?? [], [modelsQuery.data]);
  const claudeAvailable = models.some((m) => m.provider === "anthropic" && m.availability === "available");
  const [includeClaude, setIncludeClaude] = useState(false);
  const [requestsRaw, setRequestsRaw] = useState("1000");
  const [custom, setCustom] = useState<Record<string, string>>({});

  const selected = useMemo(() => {
    const ids = defaultModels(models);
    if (includeClaude && claudeAvailable) {
      ids.push(...models.filter((m) => m.provider === "anthropic" && m.availability === "available").map((m) => m.id));
    }
    return ids;
  }, [models, includeClaude, claudeAvailable]);
  const compare = useCompare(original, optimized, selected);

  const requests = Math.min(MAX_REQUESTS, Math.max(0, Math.floor(Number(requestsRaw.replace(/,/g, "")) || 0)));

  const rows: Computed[] = useMemo(() => {
    const out = (compare.data?.rows ?? []).map((row): Computed => {
      const customRate = parsePrice(custom[row.model_id] ?? "");
      let rate: number | null = null;
      let rateSource: Computed["rateSource"] = null;
      if (customRate != null) {
        rate = customRate;
        rateSource = "custom";
      } else if (row.price && row.original_tokens != null) {
        rate = inputRate(row.price, row.original_tokens);
        rateSource = "listed";
      }
      const before =
        rate != null && row.original_tokens != null ? inputCost(row.original_tokens, rate, requests) : null;
      const afterRate =
        rateSource === "listed" && row.price && row.optimized_tokens != null ? inputRate(row.price, row.optimized_tokens) : rate;
      const after =
        afterRate != null && row.optimized_tokens != null ? inputCost(row.optimized_tokens, afterRate, requests) : null;
      return { row, rate, rateSource, before, after };
    });
    // Largest monthly saving first; unpriced rows after priced ones.
    return out.sort((a, b) => {
      const sa = a.before != null && a.after != null ? a.before - a.after : -Infinity;
      const sb = b.before != null && b.after != null ? b.before - b.after : -Infinity;
      return sb - sa || a.row.display_name.localeCompare(b.row.display_name);
    });
  }, [compare.data, custom, requests]);

  const sources = useMemo(() => {
    const seen = new Map<string, string>();
    for (const r of compare.data?.rows ?? []) if (r.price) seen.set(r.price.source, r.price.checked_on);
    return [...seen.entries()];
  }, [compare.data]);

  return (
    <div className="px-4 py-4 sm:px-6">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <label className="flex flex-col gap-1.5 text-[12px]">
          <span className="text-fg-subtle">Requests per month</span>
          <input
            id={`${id}-requests`}
            inputMode="numeric"
            value={requestsRaw}
            onChange={(e) => setRequestsRaw(e.target.value)}
            className="h-8 w-36 rounded-md border border-border bg-surface px-2.5 font-mono text-[13px] tabular-nums outline-none focus:border-accent"
          />
        </label>
        {claudeAvailable ? (
          <label className="flex items-center gap-2 pb-1.5 text-[12px] text-fg-muted">
            <input type="checkbox" checked={includeClaude} onChange={(e) => setIncludeClaude(e.target.checked)} />
            Include Claude models (sends both texts to Anthropic for counting)
          </label>
        ) : null}
        {compare.isFetching ? <Spinner className="mb-2 size-3.5 text-fg-subtle" /> : null}
      </div>

      <p className="mt-3 text-[12px] leading-relaxed text-fg-subtle">
        Each model counts with its own tokenizer, so token numbers differ between models and are not comparable;
        costs are. Costs cover input tokens only: shortening a prompt does not change the length of the answer.
      </p>

      {compare.isError ? (
        <p className="mt-4 text-[13px] text-danger">
          {compare.error instanceof ApiError ? compare.error.message : "Comparison failed."}
        </p>
      ) : !compare.data ? (
        <p className="mt-4 flex items-center gap-2 text-[13px] text-fg-muted">
          <Spinner className="size-3.5" /> Counting with each model…
        </p>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[420px] text-[13px]" aria-label="Cost by model">
            <thead>
              <tr className="text-left text-[11px] text-fg-subtle">
                <th className="pb-2 font-medium">Model and input price</th>
                <th className="pb-2 text-right font-medium">Tokens</th>
                <th className="pb-2 text-right font-medium">Per month</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ row, rateSource, before, after }) => {
                const ok = row.status === "ok" && row.original_tokens != null && row.optimized_tokens != null;
                const saved = ok ? row.original_tokens! - row.optimized_tokens! : null;
                const invalid = !!custom[row.model_id] && parsePrice(custom[row.model_id]!) == null;
                return (
                  <tr key={row.model_id} className="border-t border-border align-top">
                    <td className="py-2.5 pr-3">
                      <div className="font-medium">{row.display_name}</div>
                      <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-fg-subtle">
                        {row.tokenizer_id.split("/")[1]}
                        <CountKindBadge kind={row.count_kind} />
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[12px]">
                        {row.price ? (
                          <span
                            className={cn("font-mono tabular-nums", rateSource === "custom" && "text-fg-subtle line-through")}
                            title={row.price.note ?? undefined}
                          >
                            ${row.price.input_per_mtok.toFixed(2)} / 1M
                          </span>
                        ) : null}
                        <input
                          aria-label={`Custom input price for ${row.display_name}, USD per million tokens`}
                          placeholder={row.price ? "override" : "enter price"}
                          value={custom[row.model_id] ?? ""}
                          onChange={(e) => setCustom((c) => ({ ...c, [row.model_id]: e.target.value }))}
                          aria-invalid={invalid || undefined}
                          className={cn(
                            "h-6 w-24 rounded border border-border bg-surface px-2 font-mono text-[12px] outline-none focus:border-accent",
                            invalid && "border-danger",
                          )}
                        />
                      </div>
                      {!row.price && !custom[row.model_id] ? (
                        <span className="mt-1 block text-[11px] text-fg-subtle">{row.no_price_reason}</span>
                      ) : null}
                    </td>
                    {ok ? (
                      <td className="py-2.5 text-right font-mono whitespace-nowrap tabular-nums">
                        {row.original_tokens!.toLocaleString()} → {row.optimized_tokens!.toLocaleString()}
                        <span className="block text-[12px] text-success">
                          −{saved!.toLocaleString()}
                          {row.original_tokens! > 0 ? ` (${formatPct((saved! / row.original_tokens!) * 100)})` : ""}
                        </span>
                      </td>
                    ) : (
                      <td className="py-2.5 text-right text-[12px] text-warning">{row.error?.message ?? "Unavailable"}</td>
                    )}
                    <td className="py-2.5 pl-3 text-right font-mono whitespace-nowrap tabular-nums" data-testid="monthly">
                      {before != null && after != null ? (
                        <>
                          <span className="text-[12px] text-fg-subtle">
                            {formatUsd(before)} → {formatUsd(after)}
                          </span>
                          <span className="block text-success">saves {formatUsd(before - after)}</span>
                        </>
                      ) : (
                        <span className="text-fg-subtle">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {sources.length ? (
        <p className="mt-4 text-[11px] leading-relaxed text-fg-subtle">
          Listed prices are standard-tier list prices read from{" "}
          {sources.map(([url, checked], i) => (
            <span key={url}>
              {i > 0 ? ", " : ""}
              <a href={url} target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-fg">
                {new URL(url).hostname}
              </a>{" "}
              on {checked}
            </span>
          ))}
          . Batch, cached and discounted rates are not applied.
        </p>
      ) : null}
    </div>
  );
}
