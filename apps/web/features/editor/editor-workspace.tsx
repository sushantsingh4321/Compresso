"use client";

import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useId, useMemo, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { Spinner } from "@/components/ui/spinner";
import { UploadButton, type DocumentOut } from "@/features/documents/upload";
import { optimize, useCapabilities } from "@/features/optimize/api";
import { OptimizedPanel, type OptimizeResult } from "@/features/optimize/optimized-panel";
import { useAnalysis, useModels } from "@/features/tokens/api";
import { CountKindBadge } from "@/features/tokens/count-kind";
import { InsightsPanel } from "@/features/tokens/insights-panel";
import { ModelSelect } from "@/features/tokens/model-select";
import { TokenMicroscope } from "@/features/tokens/token-microscope";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useMediaQuery } from "@/lib/use-media-query";

import {
  DEFAULT_MODEL,
  LEVEL_OPTIONS,
  MAX_INPUT_CHARS,
  MODE_OPTIONS,
  type OptimizationMode,
  useEditor,
} from "./store";
import { SAMPLES } from "./samples";
import { formatCount, textStats } from "./text-stats";

type LeftView = "edit" | "tokens";
type RightView = "insights" | "optimized";
type MobilePane = "edit" | "tokens" | "insights" | "optimized";
type Range = { start: number; end: number };

function Stat({ label, value, mono = true }: { label: string; value: React.ReactNode; mono?: boolean }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <span className="text-fg-subtle">{label}</span>
      <span className={cn("text-fg", mono && "font-mono tabular-nums")}>{value}</span>
    </div>
  );
}

function Tabs<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: readonly { value: T; label: string }[];
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div role="tablist" aria-label={label} className="flex h-full items-stretch gap-4">
      {options.map((o) => (
        <button
          key={o.value}
          role="tab"
          type="button"
          aria-selected={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            "-mb-px border-b-2 text-[13px] font-medium transition-colors",
            value === o.value ? "border-accent text-fg" : "border-transparent text-fg-muted hover:text-fg",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function EditorWorkspace({ initialMode }: { initialMode?: OptimizationMode }) {
  const { mode, level, modelId, original, setMode, setLevel, setModelId, setOriginal, clear } = useEditor();
  const [left, setLeft] = useState<LeftView>("edit");
  const [right, setRight] = useState<RightView>("insights");
  const [mobile, setMobile] = useState<MobilePane>("edit");
  const [highlightState, setHighlight] = useState<{ key: string; ranges: Range[]; for: string } | null>(null);
  const [consentFor, setConsentFor] = useState<string | null>(null);
  const [useLlm, setUseLlm] = useState(false);
  const [loadedDoc, setLoadedDoc] = useState<{ doc: DocumentOut; text: string } | null>(null);
  const [result, setResult] = useState<(OptimizeResult & { key: string }) | null>(null);
  const runId = useRef(0);
  const inputId = useId();
  const capabilities = useCapabilities();
  const llmAvailable = capabilities.data?.llm.available ?? false;
  // lg breakpoint: two panes side by side; below it, one pane at a time.
  const desktop = useMediaQuery("(min-width: 1024px)");
  const leftView: LeftView = desktop ? left : mobile === "tokens" ? "tokens" : "edit";
  const rightView: RightView = desktop ? right : mobile === "optimized" ? "optimized" : "insights";

  const modelsQuery = useModels();
  const models = useMemo(() => modelsQuery.data?.models ?? [], [modelsQuery.data]);
  const model = models.find((m) => m.id === modelId) ?? models.find((m) => m.id === DEFAULT_MODEL);
  const overLimit = original.length > MAX_INPUT_CHARS;
  const providerModel = model?.count_kind === "provider_reported";
  const consent = providerModel && consentFor === `${model?.id}:${original}`;
  const analysis = useAnalysis(overLimit ? "" : original, model, consent);
  const primary = analysis.data?.results[0];
  const localStats = textStats(original);

  const settingsKey = JSON.stringify([original, mode, level, model?.id, useLlm && llmAvailable]);
  const optimizeMutation = useMutation({
    mutationFn: (vars: { key: string; text: string; mode: OptimizationMode; level: typeof level; model: string; llm: boolean }) =>
      optimize(vars.mode, { text: vars.text, level: vars.level, model: vars.model, use_llm: vars.llm }),
    onSuccess: (data, vars) => {
      runId.current += 1;
      setResult({ id: runId.current, key: vars.key, original: vars.text, mode: vars.mode, data });
    },
  });
  const canOptimize = !!original && !overLimit && !!model && !optimizeMutation.isPending;
  const optimizeBlocked = !original
    ? "Add text to optimize"
    : overLimit
      ? "Text is too long"
      : !model
        ? "Loading models"
        : null;

  function runOptimize() {
    if (!model || !canOptimize) return;
    optimizeMutation.mutate({
      key: settingsKey,
      text: original,
      mode,
      level,
      model: model.id,
      llm: useLlm && llmAvailable,
    });
    setRight("optimized");
    setMobile("optimized");
  }

  useEffect(() => {
    if (initialMode) setMode(initialMode);
  }, [initialMode, setMode]);

  // A highlight refers to offsets in the text (and model) it was made for.
  const highlightFor = `${modelId}:${original}`;
  const highlight = highlightState?.for === highlightFor ? highlightState : null;

  const tokenValue = (() => {
    if (!original) return <span className="text-fg-subtle">—</span>;
    if (overLimit) return <span className="text-danger">text too long</span>;
    if (!model) return <Spinner className="size-3" />;
    if (providerModel && !consent) {
      return (
        <button
          type="button"
          className="text-accent underline-offset-4 hover:underline"
          onClick={() => setConsentFor(`${model.id}:${original}`)}
        >
          count with {model.display_name.split(" ")[0]}
        </button>
      );
    }
    if (analysis.isError) {
      return <span className="text-danger">{analysis.error instanceof ApiError ? analysis.error.message : "failed"}</span>;
    }
    if (primary?.status === "unavailable" || primary?.status === "error") {
      return <span className="text-warning" title={primary.error?.message}>{primary.error?.message ?? "unavailable"}</span>;
    }
    if (primary?.token_count == null) return <Spinner className="size-3" />;
    return (
      <span className="inline-flex items-center gap-1.5">
        {formatCount(primary.token_count)}
        {analysis.isFetching || analysis.pendingInput ? <Spinner className="size-3 text-fg-subtle" /> : null}
        <CountKindBadge kind={primary.count_kind} />
      </span>
    );
  })();

  const leftPane = (view: LeftView) =>
    view === "edit" ? (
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
        aria-label="Original"
        aria-describedby={`${inputId}-stats`}
        aria-invalid={overLimit || undefined}
        className={cn(
          "min-h-0 flex-1 resize-none bg-transparent px-4 py-4 text-[15px] leading-7 outline-none sm:px-6",
          "placeholder:text-fg-subtle",
          mode === "prompt" && "font-mono text-[13px] leading-6",
        )}
      />
    ) : primary?.status === "ok" && analysis.data && !analysis.pendingInput ? (
      <TokenMicroscope text={original} result={primary} highlight={highlight?.ranges} />
    ) : (
      <div className="flex flex-1 items-center justify-center p-6 text-center text-[13px] text-fg-muted">
        {!original
          ? "Add text in the Edit tab to see how it is tokenized."
          : providerModel && !consent
            ? "Claude models report a count only; choose an OpenAI, Gemini or Llama model to see token boundaries."
            : <Spinner className="size-4" />}
      </div>
    );

  const rightPane = (view: RightView) =>
    view === "insights" ? (
      <InsightsPanel
        text={original}
        data={analysis.pendingInput ? undefined : analysis.data}
        primary={analysis.pendingInput ? undefined : primary}
        model={model}
        models={models}
        activeHighlight={highlight?.key ?? null}
        onHighlight={(ranges, key) => {
          setHighlight(highlight?.key === key ? null : { key, ranges, for: highlightFor });
          setLeft("tokens");
          setMobile("tokens");
        }}
      />
    ) : (
      <OptimizedPanel
        result={result}
        pending={optimizeMutation.isPending}
        error={optimizeMutation.error}
        stale={!!result && result.key !== settingsKey}
        capabilities={capabilities.data}
        onUseText={(text) => {
          setOriginal(text);
          setLeft("edit");
          setMobile("edit");
        }}
      />
    );

  return (
    <div className="flex h-[calc(100dvh-3rem)] flex-col lg:h-dvh">
      {/* Controls */}
      <div className="flex flex-wrap items-end gap-x-6 gap-y-4 border-b border-border px-4 py-4 sm:px-6">
        <Segmented label="Mode" options={MODE_OPTIONS} value={mode} onChange={setMode} />
        <Segmented label="Level" options={LEVEL_OPTIONS} value={level} onChange={setLevel} />
        {models.length ? (
          <ModelSelect models={models} value={model?.id ?? ""} onChange={setModelId} />
        ) : modelsQuery.isError ? (
          <p className="text-[12px] text-danger">Couldn&apos;t load models.</p>
        ) : (
          <Spinner className="mb-2 size-4 text-fg-subtle" />
        )}
        {!original ? (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setOriginal(SAMPLES[mode]);
              setLeft("edit");
              setMobile("edit");
            }}
          >
            Try a sample {mode === "prompt" ? "prompt" : "text"}
          </Button>
        ) : null}
        <UploadButton
          onLoaded={(doc) => {
            setOriginal(doc.text);
            setLoadedDoc({ doc, text: doc.text });
            setLeft("edit");
            setMobile("edit");
          }}
        />
        <div className="ml-auto flex items-center gap-4">
          <label
            className={cn(
              "flex items-center gap-2 text-[13px]",
              llmAvailable ? "text-fg-muted" : "cursor-not-allowed text-fg-subtle",
            )}
            title={
              llmAvailable
                ? "Also ask Claude for a rewrite and a meaning review. Sends the text to Anthropic."
                : capabilities.data?.llm.detail
            }
          >
            <input
              type="checkbox"
              className="size-3.5 accent-[var(--accent)]"
              checked={useLlm && llmAvailable}
              disabled={!llmAvailable}
              onChange={(e) => setUseLlm(e.target.checked)}
            />
            Claude rewrite
            {!llmAvailable && capabilities.data ? <span className="text-[11px]">(needs a key)</span> : null}
          </label>
          {!llmAvailable && capabilities.data ? (
            <Link href="/workspace/settings#provider-keys" className="text-[12px] text-accent hover:underline">
              Add key
            </Link>
          ) : null}
          {optimizeBlocked ? (
            <p id={`${inputId}-optimize-note`} className="hidden text-[12px] text-fg-subtle xl:block">
              {optimizeBlocked}
            </p>
          ) : null}
          <Button
            variant="primary"
            onClick={runOptimize}
            disabled={!canOptimize}
            loading={optimizeMutation.isPending}
            aria-describedby={optimizeBlocked ? `${inputId}-optimize-note` : undefined}
          >
            Optimize
          </Button>
        </div>
      </div>

      {loadedDoc && loadedDoc.text === original ? (
        <div role="status" className="border-b border-border px-4 py-2 text-[12px] text-fg-muted sm:px-6">
          <span className="text-fg">{loadedDoc.doc.filename}</span> · {loadedDoc.doc.format.toUpperCase()}
          {loadedDoc.doc.pages != null ? ` · ${loadedDoc.doc.pages} pages` : ""} ·{" "}
          {loadedDoc.doc.characters.toLocaleString()} characters · not stored
          {loadedDoc.doc.warnings.map((w) => (
            <span key={w} className="block text-warning">
              {w}
            </span>
          ))}
        </div>
      ) : null}

      {/* Mobile pane switcher */}
      <div className="lg:hidden">
        <div className="flex h-10 border-b border-border px-4">
          <Tabs
            label="Editor panes"
            value={mobile}
            onChange={setMobile}
            options={[
              { value: "edit", label: "Edit" },
              { value: "tokens", label: "Tokens" },
              { value: "insights", label: "Insights" },
              { value: "optimized", label: "Optimized" },
            ]}
          />
        </div>
      </div>

      <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] lg:grid-cols-2">
        {/* Left: original text and its tokens */}
        <section
          aria-label="Original pane"
          className={cn(
            "flex min-h-0 flex-col border-border lg:border-r",
            !desktop && mobile !== "edit" && mobile !== "tokens" && "hidden",
          )}
        >
          <div className="hidden h-10 items-center justify-between border-b border-border px-4 sm:px-6 lg:flex">
            <Tabs
              label="Original views"
              value={left}
              onChange={setLeft}
              options={[
                { value: "edit", label: "Edit" },
                { value: "tokens", label: "Tokens" },
              ]}
            />
            {original && left === "edit" ? (
              <Button variant="ghost" size="sm" onClick={clear}>
                Clear
              </Button>
            ) : null}
          </div>
          <div className="flex min-h-0 flex-1 flex-col">{leftPane(leftView)}</div>
          <div
            id={`${inputId}-stats`}
            className="flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-border px-4 py-2.5 text-[12px] sm:px-6"
            aria-live="polite"
          >
            <Stat label="Characters" value={formatCount(localStats.characters)} />
            <Stat label="Words" value={formatCount(localStats.words)} />
            <Stat label="Lines" value={formatCount(localStats.lines)} />
            <Stat label="Tokens" value={tokenValue} />
          </div>
        </section>

        {/* Right: insights and the optimized result */}
        <section
          aria-label="Results pane"
          className={cn(
            "flex min-h-0 flex-col bg-surface/40",
            !desktop && mobile !== "insights" && mobile !== "optimized" && "hidden",
          )}
        >
          <div className="hidden h-10 items-center border-b border-border px-4 sm:px-6 lg:flex">
            <Tabs
              label="Results views"
              value={right}
              onChange={setRight}
              options={[
                { value: "insights", label: "Token insights" },
                { value: "optimized", label: "Optimized" },
              ]}
            />
          </div>
          <div className="flex min-h-0 flex-1 flex-col">{rightPane(rightView)}</div>
        </section>
      </div>
    </div>
  );
}
