"use client";

import type {
  CandidateOut,
  CapabilitiesOut,
  EditOut,
  OptimizeOut,
  VerificationOut,
} from "@compresso/shared-contracts";
import Link from "next/link";
import {
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import type { OptimizationMode } from "@/features/editor/store";
import { useSaveRun } from "@/features/history/api";
import { CostComparison } from "@/features/pricing/cost-comparison";
import { CountKindBadge } from "@/features/tokens/count-kind";
import { ApiError } from "@/lib/api";
import { RateResult } from "@/features/beta/rate-result";
import { cn } from "@/lib/cn";

import { useRecalculation } from "./api";
import {
  compose,
  initialReview,
  reviewReducer,
  segments,
  type Decision,
  type Decisions,
} from "./review";

export interface OptimizeResult {
  id: number;
  original: string;
  mode: OptimizationMode;
  data: OptimizeOut;
}

type View = "changes" | "result" | "checks" | "models";

const VERDICT: Record<
  VerificationOut["verdict"],
  { label: string; tone: "success" | "warning" | "danger" }
> = {
  passed: { label: "checks passed", tone: "success" },
  warning: { label: "check warnings", tone: "warning" },
  failed: { label: "checks failed", tone: "danger" },
};

function fmt(n: number) {
  return n.toLocaleString();
}

function Message({
  title,
  children,
}: {
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex flex-1 items-center justify-center px-6 py-12">
      <div className="max-w-sm text-center">
        <p className="text-sm font-medium">{title}</p>
        {children ? (
          <div className="mt-2 text-[13px] leading-relaxed text-fg-muted">
            {children}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export function OptimizedPanel({
  result,
  pending,
  error,
  stale,
  capabilities,
  onUseText,
}: {
  result: OptimizeResult | null;
  pending: boolean;
  error: unknown;
  stale: boolean;
  capabilities: CapabilitiesOut | undefined;
  onUseText: (text: string) => void;
}) {
  if (pending && !result) {
    return (
      <Message title="Optimizing…">
        <Spinner className="mx-auto size-4" />
      </Message>
    );
  }
  if (error && !result) {
    return (
      <Message title="Optimization failed">
        {error instanceof ApiError
          ? error.message
          : "Something went wrong. Try again."}
      </Message>
    );
  }
  if (!result) {
    return (
      <Message title="No optimized version yet">
        <p>
          Press <span className="font-medium text-fg">Optimize</span> to get
          suggested edits. Each edit lists the tokens it saves with the selected
          model&apos;s tokenizer, and you can accept or reject it.
        </p>
        {capabilities ? (
          <p className="mt-2 text-[12px] text-fg-subtle">
            {capabilities.llm.available
              ? `Claude rewriting is available (${capabilities.llm.model}${
                  capabilities.llm.key === "workspace" ? ", with your Anthropic key" : ""
                }).`
              : "Rule-based edits only. To turn on Claude rewriting, add your Anthropic key in Settings."}
          </p>
        ) : null}
      </Message>
    );
  }
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {stale || pending || error ? (
        <div
          role="status"
          className={cn(
            "flex items-center gap-2 border-b border-border px-4 py-2 text-[12px] sm:px-6",
            error ? "text-danger" : "text-warning",
          )}
        >
          {pending ? <Spinner className="size-3" /> : null}
          {pending
            ? "Optimizing again…"
            : error
              ? error instanceof ApiError
                ? error.message
                : "Optimization failed."
              : "The text or settings changed since this result. Optimize again to update it."}
        </div>
      ) : null}
      <ResultView key={result.id} result={result} onUseText={onUseText} />
    </div>
  );
}

function ResultView({
  result,
  onUseText,
}: {
  result: OptimizeResult;
  onUseText: (text: string) => void;
}) {
  const { data } = result;
  const [index, setIndex] = useState(data.selected);
  const candidate = data.candidates[index] ?? data.candidates[0]!;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {data.candidates.length > 1 ? (
        <div className="border-b border-border px-4 py-3 sm:px-6">
          <div
            role="radiogroup"
            aria-label="Results"
            className="flex flex-wrap gap-2"
          >
            {data.candidates.map((c, i) => (
              <button
                key={c.source}
                type="button"
                role="radio"
                aria-checked={i === index}
                onClick={() => setIndex(i)}
                className={cn(
                  "rounded-md border px-3 py-1.5 text-left text-[12px] transition-colors",
                  i === index
                    ? "border-accent/50 bg-accent-soft text-fg"
                    : "border-border text-fg-muted hover:text-fg",
                )}
              >
                <span className="font-medium">
                  {c.source === "llm" ? "Claude rewrite" : "Rule-based"}
                </span>
                <span className="ml-2 font-mono tabular-nums">
                  {c.token_count != null ? `${fmt(c.token_count)} tokens` : "—"}
                </span>
                {i === data.selected ? (
                  <span className="ml-2 text-accent">recommended</span>
                ) : null}
              </button>
            ))}
          </div>
          <p className="mt-2 text-[12px] text-fg-subtle">
            {data.selection_reason}
          </p>
        </div>
      ) : null}
      <CandidateReview
        key={index}
        result={result}
        candidate={candidate}
        onUseText={onUseText}
      />
    </div>
  );
}

function CandidateReview({
  result,
  candidate,
  onUseText,
}: {
  result: OptimizeResult;
  candidate: CandidateOut;
  onUseText: (text: string) => void;
}) {
  const { data, original, mode } = result;
  const edits = candidate.edits;
  const [state, dispatch] = useReducer(reviewReducer, edits, initialReview);
  const [view, setView] = useState<View>("changes");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const save = useSaveRun();
  const [savedText, setSavedText] = useState<string | null>(null);
  const composed = useMemo(
    () => compose(original, edits, state.decisions),
    [original, edits, state.decisions],
  );
  const recalc = useRecalculation(
    original,
    composed,
    candidate.text,
    mode,
    data.model_id,
  );
  const atBaseline = composed === candidate.text;

  const measured = data.measurement.status === "ok";
  const current = atBaseline
    ? candidate.token_count
    : recalc.pending
      ? undefined
      : recalc.data?.optimized_tokens;
  const verification = atBaseline
    ? candidate.verification
    : recalc.pending
      ? undefined
      : recalc.data?.verification;
  const recalculating = !atBaseline && (recalc.pending || recalc.isFetching);
  const accepted = edits.filter(
    (e) => state.decisions[e.id] === "accepted",
  ).length;
  const selected = edits.find((e) => e.id === selectedId) ?? null;
  const selectedIndex = selected ? edits.indexOf(selected) : -1;

  useEffect(() => {
    if (!copied) return;
    const id = setTimeout(() => setCopied(false), 1500);
    return () => clearTimeout(id);
  }, [copied]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(composed);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  const savedCurrent = savedText === composed;

  function saveResult() {
    save.mutate(
      {
        original,
        optimized: composed,
        mode,
        level: data.level,
        model: data.model_id,
        source: candidate.source,
        edits_total: edits.length,
        edits_accepted: accepted,
      },
      { onSuccess: () => setSavedText(composed) },
    );
  }

  function decide(id: string, decision: Decision) {
    dispatch({ type: "set", id, decision });
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Summary */}
      <div className="border-b border-border px-4 py-4 sm:px-6">
        {measured && data.original_tokens != null ? (
          <div className="flex flex-wrap items-end gap-x-6 gap-y-2">
            <div>
              <p className="text-[12px] text-fg-subtle">Tokens</p>
              <p
                className="mt-0.5 flex items-center gap-2 font-mono text-lg tabular-nums"
                data-testid="optimized-tokens"
              >
                {fmt(data.original_tokens)}
                <span className="text-fg-subtle">→</span>
                {current != null ? (
                  fmt(current)
                ) : (
                  <Spinner className="size-3.5" />
                )}
                <CountKindBadge kind={data.count_kind} />
              </p>
            </div>
            {current != null ? (
              <div>
                <p className="text-[12px] text-fg-subtle">Saved</p>
                <p
                  className="mt-0.5 font-mono text-lg text-success tabular-nums"
                  data-testid="tokens-saved"
                >
                  {fmt(data.original_tokens - current)}
                  {data.original_tokens > 0 ? (
                    <span className="ml-1.5 text-[13px]">
                      (
                      {(
                        ((data.original_tokens - current) /
                          data.original_tokens) *
                        100
                      ).toFixed(1)}
                      %)
                    </span>
                  ) : null}
                </p>
              </div>
            ) : null}
            {recalculating ? (
              <span className="mb-1 flex items-center gap-1.5 text-[12px] text-fg-subtle">
                <Spinner className="size-3" /> recounting
              </span>
            ) : null}
          </div>
        ) : (
          <p className="text-[13px] text-warning">
            Token savings unavailable:{" "}
            {data.measurement.error?.message ?? "the tokenizer could not run."}
          </p>
        )}
        <div className="mt-3 flex flex-wrap items-center gap-2 text-[12px] text-fg-muted">
          {verification ? (
            <button
              type="button"
              onClick={() => setView("checks")}
              className="cursor-pointer"
            >
              <Badge tone={VERDICT[verification.verdict].tone}>
                {VERDICT[verification.verdict].label}
              </Badge>
            </button>
          ) : null}
          {candidate.review ? (
            <Badge tone={candidate.review.equivalent ? "success" : "danger"}>
              {candidate.review.equivalent
                ? "Claude: same meaning"
                : "Claude: meaning changed"}
            </Badge>
          ) : null}
          <span>
            {accepted} of {edits.length} edits accepted
          </span>
          <span className="text-fg-subtle">· {data.tokenizer_id}</span>
        </div>
        {data.skipped_no_savings > 0 ? (
          <p className="mt-2 text-[12px] text-fg-subtle">
            {data.skipped_no_savings} rule{" "}
            {data.skipped_no_savings === 1 ? "match was" : "matches were"} left
            out because{" "}
            {data.skipped_no_savings === 1 ? "it saves" : "they save"} no tokens
            with this tokenizer.
          </p>
        ) : null}
        {(candidate.notes ?? []).map((n) => (
          <p key={n} className="mt-2 text-[12px] text-warning">
            {n}
          </p>
        ))}
      </div>

      {save.isError ? (
        <p
          role="alert"
          className="border-b border-border px-4 py-2 text-[12px] text-danger sm:px-6"
        >
          Couldn&apos;t save:{" "}
          {save.error instanceof ApiError ? save.error.message : "try again."}
        </p>
      ) : null}

      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-border px-4 py-2 sm:px-6">
        <Button
          size="sm"
          variant="ghost"
          onClick={() => dispatch({ type: "all", decision: "accepted" })}
          disabled={!edits.length}
        >
          Accept all
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => dispatch({ type: "all", decision: "rejected" })}
          disabled={!edits.length}
        >
          Reject all
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => dispatch({ type: "defaults", edits })}
          title="Back to the suggested selection"
          disabled={atBaseline}
        >
          Reset
        </Button>
        <span className="mx-1 h-4 w-px bg-border" aria-hidden />
        <Button
          size="sm"
          variant="ghost"
          onClick={() => dispatch({ type: "undo" })}
          disabled={!state.past.length}
        >
          Undo
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => dispatch({ type: "redo" })}
          disabled={!state.future.length}
        >
          Redo
        </Button>
        <div className="ml-auto flex items-center gap-1.5">
          {savedCurrent ? (
            <Link
              href="/workspace/history"
              className="px-2 text-[13px] text-success hover:underline"
            >
              Saved
            </Link>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              onClick={saveResult}
              loading={save.isPending}
              title="Save the original and this result to History"
            >
              Save
            </Button>
          )}
          <Button size="sm" variant="ghost" onClick={copy}>
            {copied ? "Copied" : "Copy"}
          </Button>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => onUseText(composed)}
            title="Replace the original with this text"
          >
            Use this text
          </Button>
        </div>
      </div>

      {/* Views */}
      <div
        className="flex h-9 items-stretch gap-4 border-b border-border px-4 sm:px-6"
        role="tablist"
        aria-label="Optimized views"
      >
        {(
          [
            ["changes", `Changes (${edits.length})`],
            ["result", "Result"],
            ["checks", "Checks"],
            ["models", "Models & cost"],
          ] as const
        ).map(([v, label]) => (
          <button
            key={v}
            type="button"
            role="tab"
            aria-selected={view === v}
            onClick={() => setView(v)}
            className={cn(
              "-mb-px border-b-2 text-[12px] font-medium transition-colors",
              view === v
                ? "border-accent text-fg"
                : "border-transparent text-fg-muted hover:text-fg",
            )}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="min-h-0 flex-1 overflow-auto">
        {view === "changes" ? (
          edits.length ? (
            <>
              <ReviewNotice edits={edits} decisions={state.decisions} />
              <InlineDiff
                original={original}
                edits={edits}
                decisions={state.decisions}
                selectedId={selectedId}
                onSelect={setSelectedId}
                mono={mode === "prompt"}
              />
            </>
          ) : (
            <Message title="No edits to suggest">
              Nothing in this text matched an edit that saves tokens at this
              level. Common words are usually a single token already, so there
              is often nothing cheaper to swap them for; savings come from wordy
              phrases and filler. Try a higher level
              {data.llm.status === "not_requested"
                ? " or a Claude rewrite"
                : ""}
              .
            </Message>
          )
        ) : view === "models" ? (
          <CostComparison original={original} optimized={composed} />
        ) : view === "result" ? (
          <>
            <pre
              className={cn(
                "px-4 py-4 text-[15px] leading-7 break-words whitespace-pre-wrap sm:px-6",
                mode === "prompt"
                  ? "font-mono text-[13px] leading-6"
                  : "font-sans",
              )}
              aria-label="Optimized text"
            >
              {composed}
            </pre>
            {composed !== original ? (
              <div className="px-4 pb-6 sm:px-6">
                <RateResult
                  key={composed}
                  original={original}
                  optimized={composed}
                  edits={edits.filter((e) => state.decisions[e.id] === "accepted")}
                  mode={mode}
                  level={data.level}
                  modelId={data.model_id}
                />
              </div>
            ) : null}
          </>
        ) : (
          <Checks
            verification={verification}
            candidate={candidate}
            data={data}
            atBaseline={atBaseline}
          />
        )}
      </div>

      {selected && view === "changes" ? (
        <EditCard
          edit={selected}
          decision={state.decisions[selected.id] ?? "rejected"}
          position={`${selectedIndex + 1} of ${edits.length}`}
          onDecide={(d) => decide(selected.id, d)}
          onPrev={
            selectedIndex > 0
              ? () => setSelectedId(edits[selectedIndex - 1]!.id)
              : undefined
          }
          onNext={
            selectedIndex < edits.length - 1
              ? () => setSelectedId(edits[selectedIndex + 1]!.id)
              : undefined
          }
          onClose={() => setSelectedId(null)}
        />
      ) : null}
    </div>
  );
}

function shown(text: string) {
  // Whitespace-only edits would be invisible; draw the characters.
  return /^\s+$/.test(text)
    ? text.replace(/ /g, "·").replace(/\t/g, "→").replace(/\n/g, "↵\n")
    : text;
}

function InlineDiff({
  original,
  edits,
  decisions,
  selectedId,
  onSelect,
  mono,
}: {
  original: string;
  edits: readonly EditOut[];
  decisions: Record<string, Decision>;
  selectedId: string | null;
  onSelect: (id: string) => void;
  mono: boolean;
}) {
  const parts = useMemo(
    () => segments(original, edits, decisions),
    [original, edits, decisions],
  );
  const refs = useRef(new Map<string, HTMLElement>());

  useEffect(() => {
    if (selectedId)
      refs.current.get(selectedId)?.scrollIntoView({ block: "nearest" });
  }, [selectedId]);

  function onKey(e: KeyboardEvent, id: string) {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onSelect(id);
    }
  }

  return (
    <div
      className={cn(
        "px-4 py-4 break-words whitespace-pre-wrap sm:px-6",
        mono ? "font-mono text-[13px] leading-6" : "text-[15px] leading-7",
      )}
      data-testid="inline-diff"
    >
      {parts.map((p, i) => {
        if (p.kind === "text") return <span key={i}>{p.text}</span>;
        const { edit, decision } = p;
        const isSelected = edit.id === selectedId;
        const accepted = decision === "accepted";
        return (
          <span
            key={edit.id}
            ref={(el) => {
              if (el) refs.current.set(edit.id, el);
              else refs.current.delete(edit.id);
            }}
            role="button"
            tabIndex={0}
            aria-pressed={isSelected}
            aria-label={`${accepted ? "Accepted" : "Rejected"} edit: ${edit.original.trim() || "whitespace"} to ${edit.replacement.trim() || "nothing"}`}
            data-edit={edit.id}
            data-decision={decision}
            onClick={() => onSelect(edit.id)}
            onKeyDown={(e) => onKey(e, edit.id)}
            className={cn(
              "cursor-pointer rounded-[3px] outline-none focus-visible:ring-2 focus-visible:ring-accent-ring",
              isSelected && "ring-2 ring-accent/60",
              edit.issues.length > 0 &&
                "outline-1 outline-offset-1 outline-warning/60 outline-dashed",
            )}
          >
            {accepted ? (
              <>
                {edit.original ? (
                  <del
                    className={cn(
                      "text-fg-subtle decoration-danger/60",
                      edit.replacement && "mr-[3px]",
                    )}
                  >
                    {shown(edit.original)}
                  </del>
                ) : null}
                {edit.replacement ? (
                  <ins className="bg-success/15 text-fg no-underline">
                    {shown(edit.replacement)}
                  </ins>
                ) : null}
              </>
            ) : edit.original ? (
              <span className="underline decoration-accent/60 decoration-dotted underline-offset-4">
                {shown(edit.original)}
              </span>
            ) : (
              <span className="text-fg-subtle" aria-hidden>
                ⁺
              </span>
            )}
          </span>
        );
      })}
    </div>
  );
}

/** Dictionary synonyms start unapplied: say how many there are and what they would save. */
function ReviewNotice({
  edits,
  decisions,
}: {
  edits: readonly EditOut[];
  decisions: Decisions;
}) {
  const review = edits.filter((e) => e.needs_review);
  if (!review.length) return null;
  const pending = review.filter((e) => decisions[e.id] !== "accepted");
  const tokens = pending.reduce((sum, e) => sum + (e.tokens_saved ?? 0), 0);
  return (
    <p
      className="border-b border-border bg-surface px-4 py-2 text-[12px] text-fg-muted sm:px-6"
      role="note"
    >
      {review.length} dictionary {review.length === 1 ? "synonym" : "synonyms"}{" "}
      suggested
      {pending.length ? (
        <>
          {" "}
          · {pending.length} not applied yet
          {tokens ? (
            <span className="font-mono text-success tabular-nums">
              {" "}
              (−{tokens} tokens)
            </span>
          ) : null}
          . A synonym can fit one sentence and not another, so check each one
          and accept it if it keeps your meaning.
        </>
      ) : (
        " · all accepted."
      )}
    </p>
  );
}

function EditCard({
  edit,
  decision,
  position,
  onDecide,
  onPrev,
  onNext,
  onClose,
}: {
  edit: EditOut;
  decision: Decision;
  position: string;
  onDecide: (d: Decision) => void;
  onPrev?: () => void;
  onNext?: () => void;
  onClose: () => void;
}) {
  return (
    <div
      className="border-t border-border bg-surface px-4 py-3 sm:px-6"
      role="region"
      aria-label="Selected edit"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2 text-[12px]">
            <Badge>{edit.category_label}</Badge>
            {edit.needs_review ? (
              <Badge tone="warning">Check meaning</Badge>
            ) : null}
            {edit.level ? (
              <span className="text-fg-subtle">{edit.level}</span>
            ) : null}
            <span className="text-fg-subtle">{position}</span>
            {edit.tokens_saved != null ? (
              <span
                className="font-mono text-success tabular-nums"
                title="Measured on the surrounding sentence"
              >
                −{edit.tokens_saved}{" "}
                {edit.tokens_saved === 1 ? "token" : "tokens"}
              </span>
            ) : (
              <span className="text-fg-subtle">savings not measured</span>
            )}
          </div>
          <p className="mt-1.5 text-[13px] break-words">
            <span className="text-fg-muted line-through">
              {shown(edit.original) || "∅"}
            </span>
            <span className="mx-1.5 text-fg-subtle">→</span>
            <span className="text-fg">
              {shown(edit.replacement) || "(removed)"}
            </span>
          </p>
          <p className="mt-1 text-[12px] text-fg-muted">{edit.reason}</p>
          {edit.issues.map((issue) => (
            <p key={issue} className="mt-1 text-[12px] text-warning">
              {issue}
            </p>
          ))}
        </div>
        <Button
          size="sm"
          variant="ghost"
          onClick={onClose}
          aria-label="Close edit details"
        >
          ✕
        </Button>
      </div>
      <div className="mt-2.5 flex items-center gap-1.5">
        <Button
          size="sm"
          variant={decision === "accepted" ? "primary" : "secondary"}
          onClick={() => onDecide("accepted")}
          aria-pressed={decision === "accepted"}
        >
          Accept
        </Button>
        <Button
          size="sm"
          variant={decision === "rejected" ? "primary" : "secondary"}
          onClick={() => onDecide("rejected")}
          aria-pressed={decision === "rejected"}
        >
          Reject
        </Button>
        <div className="ml-auto flex gap-1.5">
          <Button size="sm" variant="ghost" onClick={onPrev} disabled={!onPrev}>
            Previous
          </Button>
          <Button size="sm" variant="ghost" onClick={onNext} disabled={!onNext}>
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}

function Checks({
  verification,
  candidate,
  data,
  atBaseline,
}: {
  verification: VerificationOut | undefined;
  candidate: CandidateOut;
  data: OptimizeOut;
  atBaseline: boolean;
}) {
  return (
    <div className="px-4 py-4 sm:px-6">
      <h3 className="text-[11px] font-medium tracking-wide text-fg-subtle uppercase">
        Critical information
      </h3>
      {verification ? (
        <>
          <p className="mt-2 text-[12px] text-fg-muted">
            {verification.disclaimer}
          </p>
          {verification.checks.length ? (
            <table className="mt-3 w-full text-[13px]">
              <thead>
                <tr className="text-left text-[11px] text-fg-subtle">
                  <th className="pb-1.5 font-medium">Category</th>
                  <th className="pb-1.5 text-right font-medium">Original</th>
                  <th className="pb-1.5 text-right font-medium">Optimized</th>
                  <th className="pb-1.5 pl-3 font-medium">Result</th>
                </tr>
              </thead>
              <tbody>
                {verification.checks.map((c) => (
                  <tr
                    key={c.category}
                    className="border-t border-border align-top"
                  >
                    <td className="py-1.5">{c.label}</td>
                    <td className="py-1.5 text-right font-mono tabular-nums">
                      {c.original_count}
                    </td>
                    <td className="py-1.5 text-right font-mono tabular-nums">
                      {c.optimized_count}
                    </td>
                    <td className="py-1.5 pl-3">
                      <span
                        className={
                          c.status === "passed"
                            ? "text-success"
                            : c.status === "warning"
                              ? "text-warning"
                              : "text-danger"
                        }
                      >
                        {c.status}
                      </span>
                      {[
                        ...c.missing.map((v) => `removed “${v}”`),
                        ...c.added.map((v) => `added “${v}”`),
                        ...(c.status !== "passed"
                          ? c.fewer.map((v) => `fewer “${v}”`)
                          : []),
                      ].map((t) => (
                        <span
                          key={t}
                          className="block text-[12px] break-words text-fg-muted"
                        >
                          {t}
                        </span>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="mt-3 text-[13px] text-fg-muted">
              No negations, numbers, names or other critical items were found.
            </p>
          )}
        </>
      ) : (
        <p className="mt-3 flex items-center gap-2 text-[13px] text-fg-muted">
          <Spinner className="size-3.5" /> Checking your selection…
        </p>
      )}

      <h3 className="mt-6 text-[11px] font-medium tracking-wide text-fg-subtle uppercase">
        Meaning review by Claude
      </h3>
      {candidate.review ? (
        <div className="mt-2 text-[13px]">
          <p
            className={
              candidate.review.equivalent ? "text-success" : "text-danger"
            }
          >
            {candidate.review.equivalent
              ? "No change in meaning found."
              : "Claude found changes in meaning:"}
          </p>
          <ul className="mt-2 space-y-2">
            {candidate.review.issues.map((i, n) => (
              <li key={n} className="text-[12px] text-fg-muted">
                <Badge>{i.kind}</Badge>{" "}
                <span className="text-fg">{i.explanation}</span>
                <span className="block">
                  “{i.original}” → “{i.rewritten}”
                </span>
              </li>
            ))}
          </ul>
          {!atBaseline ? (
            <p className="mt-2 text-[12px] text-fg-subtle">
              This review covers the suggested result, not your changes to it.
            </p>
          ) : null}
          <p className="mt-2 text-[12px] text-fg-subtle">
            Reviewed by {candidate.review.model}.
          </p>
        </div>
      ) : (
        <p className="mt-2 text-[13px] text-fg-muted">
          {data.llm.status === "not_configured"
            ? (data.llm.detail ?? "Not available: add your Anthropic key in Settings.")
            : data.llm.status === "not_requested"
              ? "Not run. Turn on Claude rewrite before optimizing to get a review."
              : candidate.source === "rules" && data.llm.status === "used"
                ? "The review ran on the Claude rewrite. Rule-based edits are checked deterministically above."
                : (data.llm.error?.message ?? data.llm.detail ?? "Not run.")}
        </p>
      )}
    </div>
  );
}
