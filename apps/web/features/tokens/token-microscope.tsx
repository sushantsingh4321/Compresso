"use client";

import type { ModelResult, TokenOut, WordOut } from "@compresso/shared-contracts";
import { Fragment, useMemo, useState, type MouseEvent } from "react";


import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

import { clusterTokens, tokenRepr, tokensInRange, visible, wordAt } from "./clusters";

const RENDER_LIMIT = 6000;

type Selection = { start: number; end: number; source: "token" | "range" };

export function TokenMicroscope({
  text,
  result,
  highlight,
}: {
  text: string;
  result: ModelResult;
  /** Character ranges to emphasise (e.g. an expensive word chosen in Insights). */
  highlight?: readonly { start: number; end: number }[];
}) {
  const tokens = useMemo(() => result.tokens ?? [], [result.tokens]);
  const words = useMemo(() => result.words ?? [], [result.words]);
  const clusters = useMemo(() => clusterTokens(tokens), [tokens]);
  const shown = clusters.length > RENDER_LIMIT ? clusters.slice(0, RENDER_LIMIT) : clusters;
  const [selection, setSelection] = useState<Selection | null>(null);

  const highlighted = useMemo(() => {
    const set = new Set<number>();
    for (const h of highlight ?? []) for (const t of tokensInRange(tokens, h.start, h.end)) set.add(t.i);
    return set;
  }, [highlight, tokens]);

  const selected = useMemo(
    () => (selection ? new Set(tokensInRange(tokens, selection.start, selection.end).map((t) => t.i)) : null),
    [selection, tokens],
  );

  function onMouseUp() {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    const a = (range.startContainer.parentElement ?? null)?.closest<HTMLElement>("[data-s]");
    const b = (range.endContainer.parentElement ?? null)?.closest<HTMLElement>("[data-s]");
    if (!a || !b) return;
    const start = Math.min(Number(a.dataset.s), Number(b.dataset.s));
    const end = Math.max(Number(a.dataset.e), Number(b.dataset.e));
    setSelection({ start, end, source: "range" });
  }

  function onClusterClick(event: MouseEvent, start: number, end: number) {
    if (window.getSelection()?.isCollapsed === false) return;
    event.stopPropagation();
    setSelection((cur) => (cur && cur.start === start && cur.end === end ? null : { start, end, source: "token" }));
  }

  if (!result.boundaries_available) {
    return (
      <div className="p-6 text-sm text-fg-muted">
        This tokenizer reports a count only, so token boundaries can&apos;t be shown.
      </div>
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div
        className="min-h-0 flex-1 overflow-auto px-4 py-4 font-mono text-[13px] leading-[1.9] break-words whitespace-pre-wrap sm:px-6"
        onMouseUp={onMouseUp}
        aria-label="Tokenized text. Click a token, or select text, to inspect it."
      >
        {shown.map((c, n) => {
          const multi = c.tokens.length > 1;
          const isSelected = c.tokens.some((i) => selected?.has(i));
          const isHighlighted = c.tokens.some((i) => highlighted.has(i));
          const raw = text.slice(c.start, c.end);
          return (
            <Fragment key={c.start}>
              <span
                data-s={c.start}
                data-e={c.end}
                role="button"
                tabIndex={0}
                onClick={(e) => onClusterClick(e, c.start, c.end)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelection({ start: c.start, end: c.end, source: "token" });
                  }
                }}
                title={multi ? `${c.tokens.length} tokens share this character` : `token #${c.tokens[0]}`}
                className={cn(
                  "cursor-pointer rounded-[3px] px-px transition-colors",
                  n % 2 === 0 ? "bg-accent-soft" : "bg-surface-3",
                  multi && "outline outline-1 outline-dashed outline-warning/70",
                  isHighlighted && "bg-warning/25",
                  isSelected && "bg-accent text-accent-fg",
                )}
              >
                {visible(raw)}
              </span>
            </Fragment>
          );
        })}
        {shown.length < clusters.length ? (
          <p className="mt-4 font-sans text-[12px] text-fg-subtle">
            Showing the first {RENDER_LIMIT.toLocaleString()} of {clusters.length.toLocaleString()} token groups.
            Counts and insights cover the full text.
          </p>
        ) : null}
      </div>
      <SelectionDetails text={text} tokens={tokens} words={words} selection={selection} onClear={() => setSelection(null)} />
    </div>
  );
}

function SelectionDetails({
  text,
  tokens,
  words,
  selection,
  onClear,
}: {
  text: string;
  tokens: readonly TokenOut[];
  words: readonly WordOut[];
  selection: Selection | null;
  onClear: () => void;
}) {
  if (!selection) {
    return (
      <div className="border-t border-border px-4 py-2.5 text-[12px] text-fg-subtle sm:px-6">
        Click a token or select text to see its token fragments and IDs. Dashed outlines mark
        characters split across tokens.
      </div>
    );
  }
  const inRange = tokensInRange(tokens, selection.start, selection.end);
  const wi = selection.source === "token" ? wordAt(words, selection.start) : -1;
  const word = wi >= 0 ? words[wi] : undefined;
  return (
    <div className="max-h-[40%] overflow-auto border-t border-border px-4 py-3 sm:px-6" aria-live="polite">
      <div className="flex items-center justify-between gap-3">
        <p className="text-[13px]">
          <span className="font-medium">
            {inRange.length} token{inRange.length === 1 ? "" : "s"}
          </span>{" "}
          <span className="text-fg-subtle">
            for {tokenRepr(text.slice(selection.start, selection.end)).slice(0, 80)}
          </span>
        </p>
        <button type="button" onClick={onClear} className="text-[12px] text-fg-muted hover:text-fg">
          Clear
        </button>
      </div>
      {word ? (
        <p className="mt-1 text-[12px] text-fg-muted">
          Word {tokenRepr(text.slice(word.start, word.end))} uses {word.token_end - word.token_start} token
          {word.token_end - word.token_start === 1 ? "" : "s"}
          {word.shared ? (
            <>
              {" "}
              <Badge tone="warning">shared</Badge> — a token also covers a neighbouring word, so this
              attribution is approximate.
            </>
          ) : (
            <> — exact attribution.</>
          )}
        </p>
      ) : null}
      <table className="mt-2 w-full text-left font-mono text-[12px]">
        <thead className="text-fg-subtle">
          <tr>
            <th className="py-1 pr-3 font-normal">#</th>
            <th className="py-1 pr-3 font-normal">ID</th>
            <th className="py-1 pr-3 font-normal">Fragment</th>
            <th className="py-1 font-normal">Chars</th>
          </tr>
        </thead>
        <tbody>
          {inRange.slice(0, 200).map((t) => (
            <tr key={t.i} className="border-t border-border">
              <td className="py-1 pr-3 text-fg-subtle">{t.i}</td>
              <td className="py-1 pr-3 tabular-nums">{t.id ?? "—"}</td>
              <td className="py-1 pr-3">
                {t.partial ? (
                  <span title="This token holds part of a multi-byte character">
                    bytes {t.bytes_hex} <span className="text-fg-subtle">of {tokenRepr(text.slice(t.start, t.end))}</span>
                  </span>
                ) : (
                  tokenRepr(text.slice(t.start, t.end))
                )}
              </td>
              <td className="py-1 tabular-nums text-fg-subtle">
                {t.start}–{t.end}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {inRange.length > 200 ? (
        <p className="mt-1 text-[12px] text-fg-subtle">First 200 of {inRange.length} tokens shown.</p>
      ) : null}
    </div>
  );
}
