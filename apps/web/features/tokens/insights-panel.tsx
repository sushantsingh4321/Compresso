"use client";

import type { AnalyzeOut, ModelOut, ModelResult } from "@compresso/shared-contracts";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

import { analyze, PROVIDER_LABEL } from "./api";
import { CountKindBadge } from "./count-kind";

type Range = { start: number; end: number };

function Section({ title, children, aside }: { title: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section className="border-b border-border px-4 py-4 sm:px-6">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="text-[11px] font-medium tracking-wide text-fg-subtle uppercase">{title}</h3>
        {aside}
      </div>
      {children}
    </section>
  );
}

export function InsightsPanel({
  text,
  data,
  primary,
  model,
  models,
  onHighlight,
  activeHighlight,
}: {
  text: string;
  data: AnalyzeOut | undefined;
  primary: ModelResult | undefined;
  model: ModelOut | undefined;
  models: readonly ModelOut[];
  onHighlight: (ranges: Range[], key: string) => void;
  activeHighlight: string | null;
}) {
  const insights = data?.insights;
  const words = primary?.words ?? [];

  function rangesFor(wordText: string): Range[] {
    const needle = wordText.toLowerCase();
    return words.filter((w) => text.slice(w.start, w.end).toLowerCase() === needle);
  }

  return (
    <div className="min-h-0 flex-1 overflow-auto">
      <Section title="Summary">
        {primary?.status === "ok" && primary.token_count != null && data ? (
          <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-[13px] sm:grid-cols-3">
            <div>
              <dt className="text-fg-subtle">Tokens</dt>
              <dd className="mt-0.5 flex items-center gap-2 font-mono text-lg tabular-nums">
                {primary.token_count.toLocaleString()} <CountKindBadge kind={primary.count_kind} />
              </dd>
            </div>
            <div>
              <dt className="text-fg-subtle">Characters / token</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">
                {primary.token_count > 0 ? (data.stats.characters / primary.token_count).toFixed(2) : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-fg-subtle">Words / sentences</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">
                {data.stats.words.toLocaleString()} / {data.stats.sentences.toLocaleString()}
              </dd>
            </div>
            {insights ? (
              <div className="col-span-full text-[12px] text-fg-muted">
                {insights.words_exact.toLocaleString()} words map to their own tokens;{" "}
                {insights.words_shared.toLocaleString()} share a token with a neighbour (attribution approximate).
              </div>
            ) : null}
            {(primary.notes ?? []).map((n) => (
              <p key={n} className="col-span-full text-[12px] leading-relaxed text-fg-subtle">
                {n}
              </p>
            ))}
          </dl>
        ) : (
          <p className="text-[13px] text-fg-muted">
            {model ? "Type or paste text to analyze it." : "Choose a model."}
          </p>
        )}
      </Section>

      {insights ? (
        <>
          <Section title="Expensive words" aside={<span className="text-[12px] text-fg-subtle">3+ tokens</span>}>
            {insights.expensive_words.length === 0 ? (
              <p className="text-[13px] text-fg-muted">No word needs three or more tokens.</p>
            ) : (
              <ul className="flex flex-col">
                {insights.expensive_words.map((w) => {
                  const key = `w:${w.text.toLowerCase()}`;
                  return (
                    <li key={key}>
                      <button
                        type="button"
                        onClick={() => onHighlight(rangesFor(w.text), key)}
                        aria-pressed={activeHighlight === key}
                        className={cn(
                          "flex w-full items-center justify-between gap-3 rounded-md px-2 py-1.5 text-left text-[13px] transition-colors hover:bg-surface-2",
                          activeHighlight === key && "bg-surface-3",
                        )}
                      >
                        <span className="truncate font-mono">{w.text}</span>
                        <span className="flex shrink-0 items-center gap-2 text-[12px] text-fg-muted tabular-nums">
                          {w.tokens_min === w.tokens_max ? w.tokens_max : `${w.tokens_min}–${w.tokens_max}`} tokens
                          {w.occurrences > 1 ? ` × ${w.occurrences}` : ""}
                          {!w.exact ? <Badge tone="warning">shared</Badge> : null}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </Section>

          <Section title="Repeated phrases">
            {insights.repeated_phrases.length === 0 ? (
              <p className="text-[13px] text-fg-muted">No phrase of three or more words repeats.</p>
            ) : (
              <ul className="flex flex-col">
                {insights.repeated_phrases.map((p) => {
                  const key = `p:${p.first_start}`;
                  return (
                    <li key={key}>
                      <button
                        type="button"
                        onClick={() => onHighlight(allOccurrences(text, p.text), key)}
                        aria-pressed={activeHighlight === key}
                        className={cn(
                          "flex w-full items-center justify-between gap-3 rounded-md px-2 py-1.5 text-left text-[13px] transition-colors hover:bg-surface-2",
                          activeHighlight === key && "bg-surface-3",
                        )}
                      >
                        <span className="truncate">“{p.text}”</span>
                        <span className="shrink-0 text-[12px] text-fg-muted tabular-nums">
                          ×{p.occurrences} · {p.repeat_tokens} tokens in repeats
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
            <p className="mt-3 text-[12px] text-fg-subtle">
              Repeats are found by exact matching. Whether one can be removed safely is decided by the
              optimization engine (Phase 2).
            </p>
          </Section>
        </>
      ) : null}

      <ModelComparison text={text} models={models} />
    </div>
  );
}

function allOccurrences(text: string, phrase: string): Range[] {
  const out: Range[] = [];
  const hay = text.toLowerCase();
  const needle = phrase.toLowerCase();
  let i = hay.indexOf(needle);
  while (i !== -1) {
    out.push({ start: i, end: i + needle.length });
    i = hay.indexOf(needle, i + needle.length);
  }
  return out;
}

function ModelComparison({ text, models }: { text: string; models: readonly ModelOut[] }) {
  const usable = models.filter((m) => m.availability === "available");
  // null until the user changes the selection, so defaults follow the loaded model list.
  const [chosen, setChosen] = useState<string[] | null>(null);
  const picked =
    chosen ?? ["gpt-4o", "gemini-2.5-flash", "gpt-4"].filter((id) => usable.some((m) => m.id === id));
  const compare = useMutation({
    mutationFn: (ids: string[]) => analyze({ text, models: ids, include_tokens: false, include_insights: false }),
  });
  const sendsToProvider = picked.some((id) => models.find((m) => m.id === id)?.count_kind === "provider_reported");

  function toggle(id: string) {
    setChosen(picked.includes(id) ? picked.filter((x) => x !== id) : picked.length >= 8 ? picked : [...picked, id]);
  }

  return (
    <Section
      title="Compare models"
      aside={
        <Button
          size="sm"
          variant="secondary"
          disabled={!text || picked.length === 0}
          loading={compare.isPending}
          onClick={() => compare.mutate(picked)}
        >
          Compare {picked.length > 0 ? picked.length : ""}
        </Button>
      }
    >
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Models to compare (up to 8)">
        {usable.map((m) => {
          const on = picked.includes(m.id);
          return (
            <button
              key={m.id}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(m.id)}
              className={cn(
                "h-7 rounded-md border px-2 text-[12px] transition-colors",
                on ? "border-accent/50 bg-accent-soft text-fg" : "border-border text-fg-muted hover:text-fg",
              )}
            >
              {m.display_name}
            </button>
          );
        })}
      </div>
      {sendsToProvider ? (
        <p className="mt-2 text-[12px] text-warning">
          Claude counts are made by Anthropic: comparing sends this text to Anthropic&apos;s API.
        </p>
      ) : null}
      <p className="mt-2 text-[12px] text-fg-subtle">
        Each model is counted with its own tokenizer. Counts differ between tokenizers by design.
      </p>
      {compare.isError ? (
        <p role="alert" className="mt-3 text-[13px] text-danger">
          {compare.error instanceof ApiError ? compare.error.message : "Comparison failed."}
        </p>
      ) : null}
      {compare.data ? <ComparisonTable data={compare.data} models={models} /> : null}
    </Section>
  );
}

function ComparisonTable({ data, models }: { data: AnalyzeOut; models: readonly ModelOut[] }) {
  const ok = data.results.filter((r) => r.status === "ok" && r.token_count != null);
  const min = ok.length ? Math.min(...ok.map((r) => r.token_count!)) : 0;
  return (
    <table className="mt-4 w-full text-left text-[13px]">
      <thead className="text-[12px] text-fg-subtle">
        <tr>
          <th className="py-1.5 pr-3 font-normal">Model</th>
          <th className="py-1.5 pr-3 font-normal">Tokenizer</th>
          <th className="py-1.5 pr-3 text-right font-normal">Tokens</th>
          <th className="py-1.5 font-normal">Kind</th>
        </tr>
      </thead>
      <tbody>
        {data.results.map((r) => {
          const m = models.find((x) => x.id === r.model_id);
          return (
            <tr key={r.model_id} className="border-t border-border">
              <td className="py-1.5 pr-3">
                {m?.display_name ?? r.model_id}
                <span className="ml-1.5 text-[11px] text-fg-subtle">{m ? PROVIDER_LABEL[m.provider] : ""}</span>
              </td>
              <td className="py-1.5 pr-3 font-mono text-[12px] text-fg-muted">{r.tokenizer_id.split("/")[1]}</td>
              <td className="py-1.5 pr-3 text-right font-mono tabular-nums">
                {r.status === "ok" && r.token_count != null ? (
                  <span className={cn(r.token_count === min && ok.length > 1 && "text-success")}>
                    {r.token_count.toLocaleString()}
                  </span>
                ) : (
                  <span className="text-fg-subtle" title={r.error?.message}>
                    {r.status === "unavailable" ? "unavailable" : "failed"}
                  </span>
                )}
              </td>
              <td className="py-1.5">{r.status === "ok" ? <CountKindBadge kind={r.count_kind} /> : null}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function AnalysisStatus({ loading }: { loading: boolean }) {
  return loading ? <Spinner className="size-3.5 text-fg-subtle" /> : null;
}
