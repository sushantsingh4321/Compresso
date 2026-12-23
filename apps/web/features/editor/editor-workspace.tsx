"use client";

import { useEffect, useId, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { cn } from "@/lib/cn";

import {
  LEVEL_OPTIONS,
  MAX_INPUT_CHARS,
  MODE_OPTIONS,
  type OptimizationMode,
  useEditor,
} from "./store";
import { formatCount, textStats } from "./text-stats";

type Pane = "original" | "optimized";

function Stat({ label, value, mono = true }: { label: string; value: React.ReactNode; mono?: boolean }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <span className="text-fg-subtle">{label}</span>
      <span className={cn("text-fg", mono && "font-mono tabular-nums")}>{value}</span>
    </div>
  );
}

export function EditorWorkspace({ initialMode }: { initialMode?: OptimizationMode }) {
  const { mode, level, original, setMode, setLevel, setOriginal, clear } = useEditor();
  const [pane, setPane] = useState<Pane>("original");
  const inputId = useId();
  const stats = textStats(original);
  const overLimit = original.length > MAX_INPUT_CHARS;

  useEffect(() => {
    if (initialMode) setMode(initialMode);
  }, [initialMode, setMode]);

  return (
    <div className="flex min-h-[calc(100dvh-3rem)] flex-col lg:min-h-dvh">
      {/* Controls */}
      <div className="flex flex-wrap items-end gap-x-6 gap-y-4 border-b border-border px-4 py-4 sm:px-6">
        <Segmented label="Mode" options={MODE_OPTIONS} value={mode} onChange={setMode} />
        <Segmented label="Level" options={LEVEL_OPTIONS} value={level} onChange={setLevel} />
        <div className="flex flex-col gap-1.5">
          <span className="text-[11px] font-medium tracking-wide text-fg-subtle uppercase">Model</span>
          <div className="flex h-8 items-center">
            <Badge>Tokenizers arrive in Phase 1</Badge>
          </div>
        </div>
        <div className="ml-auto flex items-center gap-3">
          <p id={`${inputId}-optimize-note`} className="hidden text-[12px] text-fg-subtle sm:block">
            Optimization engine ships in Phase 2
          </p>
          <Button variant="primary" disabled aria-describedby={`${inputId}-optimize-note`}>
            Optimize
          </Button>
        </div>
      </div>

      {/* Mobile pane switcher */}
      <div className="flex border-b border-border lg:hidden" role="tablist" aria-label="Editor panes">
        {(["original", "optimized"] as const).map((p) => (
          <button
            key={p}
            role="tab"
            type="button"
            aria-selected={pane === p}
            aria-controls={`${inputId}-${p}`}
            onClick={() => setPane(p)}
            className={cn(
              "h-10 flex-1 text-[13px] font-medium capitalize transition-colors",
              pane === p ? "border-b-2 border-accent text-fg" : "text-fg-muted",
            )}
          >
            {p}
          </button>
        ))}
      </div>

      {/* Split editors */}
      <div className="grid flex-1 lg:grid-cols-2">
        <section
          id={`${inputId}-original`}
          aria-label="Original pane"
          className={cn("flex min-h-[50dvh] flex-col border-border lg:border-r", pane !== "original" && "hidden lg:flex")}
        >
          <div className="flex h-10 items-center justify-between border-b border-border px-4 sm:px-6">
            <label htmlFor={inputId} className="text-[13px] font-medium">
              Original
            </label>
            {original ? (
              <Button variant="ghost" size="sm" onClick={clear}>
                Clear
              </Button>
            ) : null}
          </div>
          <textarea
            id={inputId}
            value={original}
            onChange={(e) => setOriginal(e.target.value)}
            spellCheck={mode === "text"}
            placeholder={
              mode === "prompt"
                ? "Paste a prompt. Instructions, schemas and examples will be preserved."
                : "Paste or type the text you want to make more concise."
            }
            aria-describedby={`${inputId}-stats`}
            aria-invalid={overLimit || undefined}
            className={cn(
              "min-h-0 flex-1 resize-none bg-transparent px-4 py-4 text-[15px] leading-7 outline-none sm:px-6",
              "placeholder:text-fg-subtle",
              mode === "prompt" && "font-mono text-[13px] leading-6",
            )}
          />
          <div
            id={`${inputId}-stats`}
            className="flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-border px-4 py-2.5 text-[12px] sm:px-6"
            aria-live="polite"
          >
            <Stat label="Characters" value={formatCount(stats.characters)} />
            <Stat label="Words" value={formatCount(stats.words)} />
            <Stat label="Lines" value={formatCount(stats.lines)} />
            <Stat label="Tokens" value={<span className="text-fg-subtle">needs tokenizer · P1</span>} mono={false} />
            {overLimit ? (
              <span className="text-danger" role="alert">
                Over the {formatCount(MAX_INPUT_CHARS)} character limit
              </span>
            ) : null}
          </div>
        </section>

        <section
          id={`${inputId}-optimized`}
          aria-label="Optimized pane"
          className={cn("flex min-h-[50dvh] flex-col bg-surface/40", pane !== "optimized" && "hidden lg:flex")}
        >
          <div className="flex h-10 items-center border-b border-border px-4 sm:px-6">
            <h2 className="text-[13px] font-medium">Optimized</h2>
          </div>
          <div className="flex flex-1 items-center justify-center px-6 py-12">
            <div className="max-w-xs text-center">
              <p className="text-sm font-medium">No optimized version</p>
              <p className="mt-2 text-[13px] leading-relaxed text-fg-muted">
                The optimization engine is not built yet (Phase 2). When it is, the shortest
                verified rewrite appears here with every change highlighted.
              </p>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
