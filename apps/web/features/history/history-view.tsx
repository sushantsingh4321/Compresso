"use client";

import type { RunSummaryOut } from "@compresso/shared-contracts";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { useEditor } from "@/features/editor/store";
import { formatPct, formatUsd } from "@/features/pricing/cost";
import { useAssignProject, useProjects } from "@/features/projects/api";
import { CountKindBadge } from "@/features/tokens/count-kind";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

import { HISTORY_PAGE_SIZE, useDeleteAll, useDeleteRun, useHistory, useRun } from "./api";
import { formatWhen, reduction, VerdictBadge } from "./verdict";

function Tokens({ run }: { run: RunSummaryOut }) {
  const pct = reduction(run);
  if (run.original_tokens == null || run.optimized_tokens == null) {
    return <span className="text-fg-subtle">not counted</span>;
  }
  return (
    <span className="font-mono tabular-nums">
      {run.original_tokens.toLocaleString()} → {run.optimized_tokens.toLocaleString()}
      {pct != null ? <span className="ml-1.5 text-success">−{formatPct(pct)}</span> : null}
    </span>
  );
}

export function HistoryView({ projectId }: { projectId?: string } = {}) {
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [confirmAll, setConfirmAll] = useState(false);
  const list = useHistory(page, projectId);
  const deleteAll = useDeleteAll();
  const total = list.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / HISTORY_PAGE_SIZE));

  if (list.isPending) {
    return (
      <div className="p-6">
        <Spinner className="size-4" />
      </div>
    );
  }
  if (list.isError) {
    return (
      <p className="p-6 text-sm text-danger">
        {list.error instanceof ApiError ? list.error.message : "Couldn't load history."}
      </p>
    );
  }
  if (total === 0 && projectId) {
    return (
      <p className="mx-6 my-8 max-w-xl text-sm leading-relaxed text-fg-muted">
        No saved results in this project yet. Open a result in History and choose this project under{" "}
        <span className="font-medium text-fg">Project</span>.
      </p>
    );
  }
  if (total === 0) {
    return (
      <section className="mx-6 my-8 max-w-xl">
        <h2 className="font-medium">Nothing saved yet</h2>
        <p className="mt-2 text-sm leading-relaxed text-fg-muted">
          Results appear here when you press <span className="font-medium text-fg">Save</span> in the Optimized pane.
          Compresso stores the original and the result only when you save them, and you can delete them here at any
          time.
        </p>
      </section>
    );
  }

  return (
    <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <section aria-label="Saved results" className="flex min-h-0 flex-col border-border lg:border-r">
        <div className="flex items-center justify-between gap-3 border-b border-border px-6 py-3 text-[12px] text-fg-muted">
          <span>
            {total.toLocaleString()} saved {total === 1 ? "result" : "results"}
          </span>
          {projectId ? null : confirmAll ? (
            <span className="flex items-center gap-1.5">
              <Button size="sm" variant="danger" loading={deleteAll.isPending} onClick={() => deleteAll.mutate(undefined, { onSuccess: () => { setConfirmAll(false); setSelected(null); setPage(0); } })}>
                Delete all {total}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setConfirmAll(false)}>
                Cancel
              </Button>
            </span>
          ) : (
            <Button size="sm" variant="ghost" onClick={() => setConfirmAll(true)}>
              Delete all
            </Button>
          )}
        </div>
        <ul className="min-h-0 flex-1 overflow-auto">
          {list.data.items.map((run) => (
            <li key={run.id} className="border-b border-border">
              <button
                type="button"
                onClick={() => setSelected(run.id)}
                aria-current={selected === run.id || undefined}
                className={cn(
                  "w-full px-6 py-3 text-left transition-colors hover:bg-surface-2",
                  selected === run.id && "bg-surface-2",
                )}
              >
                <span className="block truncate text-[13px] font-medium">{run.title}</span>
                <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-fg-muted">
                  <Tokens run={run} />
                  <span>{run.model_id}</span>
                  <span>{run.mode}</span>
                  <span className="text-fg-subtle">{formatWhen(run.created_at)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
        {pages > 1 ? (
          <div className="flex items-center justify-between border-t border-border px-6 py-2 text-[12px] text-fg-muted">
            <Button size="sm" variant="ghost" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
              Newer
            </Button>
            <span>
              Page {page + 1} of {pages}
            </span>
            <Button size="sm" variant="ghost" disabled={page >= pages - 1} onClick={() => setPage((p) => p + 1)}>
              Older
            </Button>
          </div>
        ) : null}
      </section>
      <section aria-label="Saved result" className="min-h-0 overflow-auto">
        {selected ? (
          <RunDetail key={selected} id={selected} onDeleted={() => setSelected(null)} />
        ) : (
          <p className="hidden p-6 text-sm text-fg-muted lg:block">Select a saved result to see both texts.</p>
        )}
      </section>
    </div>
  );
}

function RunDetail({ id, onDeleted }: { id: string; onDeleted: () => void }) {
  const run = useRun(id);
  const remove = useDeleteRun();
  const projects = useProjects();
  const assign = useAssignProject();
  const router = useRouter();
  const { setOriginal, setMode } = useEditor();

  if (run.isPending) {
    return (
      <div className="p-6">
        <Spinner className="size-4" />
      </div>
    );
  }
  if (run.isError) {
    return (
      <p className="p-6 text-sm text-danger">
        {run.error instanceof ApiError ? run.error.message : "Couldn't load this result."}
      </p>
    );
  }
  const r = run.data;

  function open(text: string) {
    setMode(r.mode);
    setOriginal(text);
    router.push(`/workspace/${r.mode}`);
  }

  return (
    <article className="px-6 py-5">
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-fg-muted">
        <VerdictBadge verdict={r.verdict} />
        <CountKindBadge kind={r.count_kind} />
        <span>
          {r.model_id} · {r.tokenizer_id.split("/")[1]} · {r.mode} · {r.level} · {r.source === "llm" ? "Claude rewrite" : "rule-based"}
        </span>
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 text-[13px] sm:grid-cols-4">
        <div>
          <dt className="text-fg-subtle">Tokens</dt>
          <dd className="mt-0.5">
            <Tokens run={r} />
          </dd>
        </div>
        <div>
          <dt className="text-fg-subtle">Edits accepted</dt>
          <dd className="mt-0.5 font-mono tabular-nums">
            {r.edits_accepted} / {r.edits_total}
          </dd>
        </div>
        <div>
          <dt className="text-fg-subtle">Input cost saved, once</dt>
          <dd className="mt-0.5 font-mono tabular-nums">
            {r.input_cost_saved != null ? formatUsd(r.input_cost_saved) : <span className="text-fg-subtle">no listed price</span>}
          </dd>
        </div>
        <div>
          <dt className="text-fg-subtle">Saved</dt>
          <dd className="mt-0.5">{formatWhen(r.created_at)}</dd>
        </div>
      </dl>
      {projects.data && projects.data.items.length > 0 ? (
        <label className="mt-4 flex items-center gap-2 text-[13px] text-fg-muted">
          Project
          <select
            value={r.project_id ?? ""}
            disabled={assign.isPending}
            onChange={(e) => assign.mutate({ runId: r.id, projectId: e.target.value || null })}
            className="h-8 rounded-md border border-border bg-surface px-2 text-[13px] text-fg"
          >
            <option value="">None</option>
            {projects.data.items.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          {assign.isError ? <span className="text-danger">Couldn&apos;t move it. Try again.</span> : null}
        </label>
      ) : null}
      <div className="mt-5 flex flex-wrap gap-2">
        <Button size="sm" variant="secondary" onClick={() => open(r.optimized_text)}>
          Open result in editor
        </Button>
        <Button size="sm" variant="ghost" onClick={() => open(r.original_text)}>
          Open original in editor
        </Button>
        <Button
          size="sm"
          variant="danger"
          className="ml-auto"
          loading={remove.isPending}
          onClick={() => remove.mutate(r.id, { onSuccess: onDeleted })}
        >
          Delete
        </Button>
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        {(
          [
            ["Original", r.original_text],
            ["Optimized", r.optimized_text],
          ] as const
        ).map(([label, text]) => (
          <div key={label}>
            <h3 className="text-[11px] font-medium tracking-wide text-fg-subtle uppercase">{label}</h3>
            <pre
              className={cn(
                "mt-2 rounded-md border border-border bg-surface p-3 break-words whitespace-pre-wrap",
                r.mode === "prompt" ? "font-mono text-[12px] leading-5" : "font-sans text-[13px] leading-6",
              )}
            >
              {text}
            </pre>
          </div>
        ))}
      </div>
    </article>
  );
}
