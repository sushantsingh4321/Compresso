"use client";

import type { InviteCreatedOut, SavingsGroupOut } from "@compresso/shared-contracts";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { formatWhen } from "@/features/history/verdict";
import { ApiError } from "@/lib/api";

import {
  useAccuracy,
  useAdminFeedback,
  useCreateInvite,
  useInvites,
  useRevokeInvite,
  useSavings,
  useSignupMode,
  useUpdateFeedback,
} from "./api";

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

function Heading({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <h2 id={id} className="text-[13px] font-medium tracking-wide text-fg-subtle uppercase">
      {children}
    </h2>
  );
}

const STATUS_TONE = { active: "success", used: "neutral", expired: "warning", revoked: "danger" } as const;

// --- invitations ------------------------------------------------------------------------

function Invites() {
  const mode = useSignupMode();
  const invites = useInvites();
  const create = useCreateInvite();
  const revoke = useRevokeInvite();
  const [email, setEmail] = useState("");
  const [note, setNote] = useState("");
  const [uses, setUses] = useState("1");
  const [days, setDays] = useState("14");
  const [created, setCreated] = useState<InviteCreatedOut | null>(null);
  const [copied, setCopied] = useState(false);

  return (
    <section aria-labelledby="invites">
      <Heading id="invites">Invitations</Heading>
      <p className="mt-2 max-w-2xl text-[13px] text-fg-muted">
        {mode.data?.mode === "invite" ? (
          <>
            Signups are <span className="font-medium text-fg">invite-only</span> (
            <code className="font-mono text-[12px]">COMPRESSO_SIGNUP_MODE=invite</code>).
          </>
        ) : (
          <>
            Signups are <span className="font-medium text-fg">open</span>: anyone can create an account and invitations
            are not checked. Set <code className="font-mono text-[12px]">COMPRESSO_SIGNUP_MODE=invite</code> for a
            private beta.
          </>
        )}{" "}
        Compresso does not send email: copy the link and send it yourself.
      </p>

      <form
        className="mt-4 grid max-w-2xl gap-3 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate(
            {
              email: email.trim() || null,
              note: note.trim() || null,
              max_uses: Number(uses) || 1,
              expires_in_days: days ? Number(days) : null,
            },
            {
              onSuccess: (data) => {
                setCreated(data);
                setCopied(false);
                setEmail("");
                setNote("");
              },
            },
          );
        }}
      >
        <TextField label="Only for this email (optional)" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <TextField label="Note (optional)" maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
        <TextField label="Uses" type="number" min={1} max={1000} value={uses} onChange={(e) => setUses(e.target.value)} />
        <label className="flex flex-col gap-1.5 text-[13px] font-medium text-fg-muted">
          Expires
          <select value={days} onChange={(e) => setDays(e.target.value)} className="h-9 rounded-md border border-border bg-surface px-2 text-sm text-fg">
            <option value="7">in 7 days</option>
            <option value="14">in 14 days</option>
            <option value="30">in 30 days</option>
            <option value="90">in 90 days</option>
            <option value="">never</option>
          </select>
        </label>
        <div className="sm:col-span-2">
          <Button type="submit" size="sm" variant="primary" loading={create.isPending}>
            Create invitation
          </Button>
          {create.isError ? <span className="ml-3 text-[13px] text-danger">{errorText(create.error)}</span> : null}
        </div>
      </form>

      {created ? (
        <div role="status" className="mt-4 max-w-2xl rounded-md border border-success/40 bg-success/5 p-3">
          <p className="text-[13px] font-medium">Invitation created. Copy the link now: it isn&apos;t shown again.</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <code className="min-w-0 flex-1 truncate rounded bg-surface-2 px-2 py-1 font-mono text-[12px]" data-testid="invite-link">
              {created.link}
            </code>
            <Button
              size="sm"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(created.link);
                  setCopied(true);
                } catch {
                  setCopied(false);
                }
              }}
            >
              {copied ? "Copied" : "Copy link"}
            </Button>
          </div>
        </div>
      ) : null}

      {invites.isError ? <p className="mt-3 text-sm text-danger">{errorText(invites.error)}</p> : null}
      {invites.data && invites.data.items.length === 0 ? <p className="mt-4 text-[13px] text-fg-muted">No invitations yet.</p> : null}
      {invites.data && invites.data.items.length > 0 ? (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[680px] text-[13px]" aria-label="Invitations">
            <thead>
              <tr className="border-b border-border text-left text-[12px] text-fg-subtle">
                <th className="py-2 pr-4 font-normal">Code</th>
                <th className="py-2 pr-4 font-normal">For</th>
                <th className="py-2 pr-4 font-normal">Status</th>
                <th className="py-2 pr-4 text-right font-normal">Used</th>
                <th className="py-2 pr-4 font-normal">Expires</th>
                <th className="py-2 pr-4 font-normal">Created</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody>
              {invites.data.items.map((i) => (
                <tr key={i.id} className="border-b border-border">
                  <td className="py-2 pr-4 font-mono text-[12px]">{i.code_prefix}…</td>
                  <td className="py-2 pr-4">
                    {i.email ?? <span className="text-fg-subtle">anyone</span>}
                    {i.note ? <span className="block text-[12px] text-fg-muted">{i.note}</span> : null}
                  </td>
                  <td className="py-2 pr-4">
                    <Badge tone={STATUS_TONE[i.status]}>{i.status}</Badge>
                  </td>
                  <td className="py-2 pr-4 text-right font-mono tabular-nums">
                    {i.uses}/{i.max_uses}
                  </td>
                  <td className="py-2 pr-4 text-fg-muted">{i.expires_at ? formatWhen(i.expires_at) : "never"}</td>
                  <td className="py-2 pr-4 text-fg-muted">
                    {formatWhen(i.created_at)}
                    {i.created_by_email ? <span className="block text-[12px]">by {i.created_by_email}</span> : null}
                  </td>
                  <td className="py-2 text-right">
                    {i.status === "active" ? (
                      <Button size="sm" variant="ghost" onClick={() => revoke.mutate(i.id)} loading={revoke.isPending && revoke.variables === i.id}>
                        Withdraw
                      </Button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

// --- feedback ---------------------------------------------------------------------------

const KIND_LABEL: Record<string, string> = { bug: "Bug", idea: "Idea", general: "General", result: "Result rating" };

function FeedbackInbox() {
  const [status, setStatus] = useState("new");
  const [kind, setKind] = useState("");
  const [offset, setOffset] = useState(0);
  const list = useAdminFeedback(status, kind, offset);
  const update = useUpdateFeedback();
  const [open, setOpen] = useState<string | null>(null);

  return (
    <section aria-labelledby="feedback" className="mt-10">
      <Heading id="feedback">Feedback</Heading>
      <div className="mt-3 flex flex-wrap gap-3">
        <label className="flex items-center gap-2 text-[13px] text-fg-muted">
          Status
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setOffset(0);
            }}
            className="h-8 rounded-md border border-border bg-surface px-2 text-[13px] text-fg"
          >
            <option value="new">New</option>
            <option value="reviewed">Reviewed</option>
            <option value="closed">Closed</option>
            <option value="">All</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-[13px] text-fg-muted">
          Kind
          <select
            value={kind}
            onChange={(e) => {
              setKind(e.target.value);
              setOffset(0);
            }}
            className="h-8 rounded-md border border-border bg-surface px-2 text-[13px] text-fg"
          >
            <option value="">All</option>
            {Object.entries(KIND_LABEL).map(([k, l]) => (
              <option key={k} value={k}>
                {l}
              </option>
            ))}
          </select>
        </label>
      </div>
      {list.isError ? <p className="mt-3 text-sm text-danger">{errorText(list.error)}</p> : null}
      {list.data && list.data.items.length === 0 ? <p className="mt-3 text-[13px] text-fg-muted">Nothing here.</p> : null}
      {list.data && list.data.items.length > 0 ? (
        <ul className="mt-3 flex flex-col gap-2" aria-label="Feedback">
          {list.data.items.map((f) => (
            <li key={f.id} className="rounded-md border border-border p-3">
              <div className="flex flex-wrap items-center gap-2 text-[12px] text-fg-muted">
                <Badge tone={f.kind === "bug" ? "danger" : f.kind === "result" ? "accent" : "neutral"}>{KIND_LABEL[f.kind]}</Badge>
                {f.meaning ? <Badge tone={f.meaning === "kept" ? "success" : "warning"}>meaning {f.meaning}</Badge> : null}
                <span>{f.user_email ?? "deleted account"}</span>
                <span>· {formatWhen(f.created_at)}</span>
                {f.page ? <span className="font-mono">· {f.page}</span> : null}
                {f.model_id ? (
                  <span>
                    · {f.mode} / {f.level} / {f.model_id}
                  </span>
                ) : null}
              </div>
              {f.message ? <p className="mt-2 text-sm whitespace-pre-wrap">{f.message}</p> : null}
              {f.rule_ids.length ? (
                <p className="mt-1 text-[12px] text-fg-muted">
                  Flagged edits: <span className="font-mono">{f.rule_ids.join(", ")}</span>
                </p>
              ) : null}
              {f.includes_texts ? (
                <div className="mt-2">
                  <button type="button" className="text-[12px] text-accent hover:underline" onClick={() => setOpen(open === f.id ? null : f.id)}>
                    {open === f.id ? "Hide texts" : "Show attached texts"}
                  </button>
                  {open === f.id ? (
                    <div className="mt-2 grid gap-2 sm:grid-cols-2">
                      <pre className="max-h-60 overflow-auto rounded bg-surface-2 p-2 text-[12px] whitespace-pre-wrap">{f.original_text}</pre>
                      <pre className="max-h-60 overflow-auto rounded bg-surface-2 p-2 text-[12px] whitespace-pre-wrap">{f.optimized_text}</pre>
                    </div>
                  ) : null}
                </div>
              ) : null}
              <div className="mt-2 flex gap-2">
                {(["new", "reviewed", "closed"] as const)
                  .filter((s) => s !== f.status)
                  .map((s) => (
                    <Button key={s} size="sm" variant="ghost" onClick={() => update.mutate({ id: f.id, status: s })}>
                      Mark {s}
                    </Button>
                  ))}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
      {list.data && list.data.total > 25 ? (
        <div className="mt-3 flex items-center gap-3 text-[13px]">
          <Button size="sm" variant="ghost" disabled={offset === 0} onClick={() => setOffset((o) => Math.max(0, o - 25))}>
            Previous
          </Button>
          <span className="text-fg-muted">
            {offset + 1}–{Math.min(offset + 25, list.data.total)} of {list.data.total}
          </span>
          <Button size="sm" variant="ghost" disabled={offset + 25 >= list.data.total} onClick={() => setOffset((o) => o + 25)}>
            Next
          </Button>
        </div>
      ) : null}
    </section>
  );
}

// --- measured savings and accuracy ------------------------------------------------------

function pct(v: number | null | undefined): string {
  return v == null ? "—" : `${v.toFixed(1)}%`;
}

function GroupTable({ label, groups }: { label: string; groups: SavingsGroupOut[] }) {
  if (!groups.length) return null;
  return (
    <div className="overflow-x-auto">
      <table className="mt-3 w-full min-w-[600px] text-[13px]" aria-label={`Savings by ${label}`}>
        <thead>
          <tr className="border-b border-border text-left text-[12px] text-fg-subtle">
            <th className="py-1.5 pr-4 font-normal">{label}</th>
            <th className="py-1.5 pr-4 text-right font-normal">Runs</th>
            <th className="py-1.5 pr-4 text-right font-normal">Tokens before → after</th>
            <th className="py-1.5 pr-4 text-right font-normal">Saved</th>
            <th className="py-1.5 pr-4 text-right font-normal">Median (p25–p75)</th>
            <th className="py-1.5 text-right font-normal">No saving</th>
          </tr>
        </thead>
        <tbody>
          {groups.map((g) => (
            <tr key={g.key} className="border-b border-border font-mono tabular-nums">
              <td className="py-1.5 pr-4 font-sans">{g.key}</td>
              <td className="py-1.5 pr-4 text-right">{g.runs.toLocaleString()}</td>
              <td className="py-1.5 pr-4 text-right">
                {g.original_tokens != null && g.optimized_tokens != null ? (
                  `${g.original_tokens.toLocaleString()} → ${g.optimized_tokens.toLocaleString()}`
                ) : (
                  <span className="font-sans text-[12px] text-fg-subtle" title="Different tokenizers count in different units">
                    {g.tokenizers} tokenizers: see below
                  </span>
                )}
              </td>
              <td className="py-1.5 pr-4 text-right">{pct(g.saved_percent)}</td>
              <td className="py-1.5 pr-4 text-right">
                {pct(g.median_percent)} ({pct(g.p25_percent)}–{pct(g.p75_percent)})
              </td>
              <td className="py-1.5 text-right">{g.no_savings_share == null ? "—" : `${Math.round(g.no_savings_share * 100)}%`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Metrics() {
  const [days, setDays] = useState(30);
  const savings = useSavings(days);
  const accuracy = useAccuracy(days);
  const s = savings.data;
  const a = accuracy.data;

  return (
    <section aria-labelledby="metrics" className="mt-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Heading id="metrics">Measured savings</Heading>
        <label className="flex items-center gap-2 text-[13px] text-fg-muted">
          Window
          <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="h-8 rounded-md border border-border bg-surface px-2 text-[13px] text-fg">
            <option value={7}>7 days</option>
            <option value={30}>30 days</option>
            <option value={90}>90 days</option>
            <option value={365}>365 days</option>
          </select>
        </label>
      </div>
      <p className="mt-2 max-w-2xl text-[13px] text-fg-muted">
        From every optimization request in the window: the token counts of the original and of the result Compresso
        selected, before the user accepts or rejects edits. Only exact counts are in the percentages, and token totals are
        shown only within one tokenizer: different tokenizers count in different units. No text is kept for this.
      </p>
      {savings.isError ? <p className="mt-3 text-sm text-danger">{errorText(savings.error)}</p> : null}
      {!s && !savings.isError ? <Spinner className="mt-3 size-4" /> : null}
      {s ? (
        <>
          <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4" data-testid="savings-summary">
            <div>
              <dt className="text-[12px] text-fg-subtle">Optimizations</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">{s.runs.toLocaleString()}</dd>
            </div>
            <div>
              <dt className="text-[12px] text-fg-subtle">Workspaces</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">{s.workspaces.toLocaleString()}</dd>
            </div>
            <div>
              <dt className="text-[12px] text-fg-subtle">Median saved per run</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">{pct(s.overall.median_percent)}</dd>
            </div>
            <div>
              <dt className="text-[12px] text-fg-subtle">Middle half of runs</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">
                {pct(s.overall.p25_percent)}–{pct(s.overall.p75_percent)}
              </dd>
            </div>
          </dl>
          <p className="mt-2 text-[12px] text-fg-subtle">
            {s.exact_runs.toLocaleString()} exact · {s.estimated_runs.toLocaleString()} estimated ·{" "}
            {s.unmeasured_runs.toLocaleString()} not measured · {s.via_web.toLocaleString()} from the web ·{" "}
            {s.via_api.toLocaleString()} from the API · Claude used in {s.claude_used.toLocaleString()}
            {s.truncated ? " · percentiles use the newest 100,000 runs" : ""}
          </p>
          {s.runs === 0 ? <p className="mt-3 text-[13px] text-fg-muted">No optimizations in this window yet.</p> : null}
          <GroupTable label="Level" groups={s.by_level} />
          <GroupTable label="Mode" groups={s.by_mode} />
          <GroupTable label="Tokenizer" groups={s.by_tokenizer} />
          <h3 className="mt-6 text-[13px] font-medium">What users kept</h3>
          <p className="mt-1 text-[13px] text-fg-muted">
            {s.saved_results.results === 0
              ? "No results saved to history in this window."
              : `${s.saved_results.results.toLocaleString()} saved results, with only the edits users accepted: a median of ${pct(s.saved_results.median_percent)} of tokens saved per result.`}
          </p>
        </>
      ) : null}

      <h2 id="accuracy" className="mt-10 text-[13px] font-medium tracking-wide text-fg-subtle uppercase">
        Meaning accuracy
      </h2>
      {accuracy.isError ? <p className="mt-3 text-sm text-danger">{errorText(accuracy.error)}</p> : null}
      {a ? (
        <>
          <p className="mt-2 text-[13px] text-fg-muted" data-testid="ratings-summary">
            {a.ratings === 0
              ? "No users have rated a result in this window yet."
              : `${a.ratings} ratings from users: meaning kept in ${a.kept}, changed in ${a.changed}.`}
          </p>
          {a.flagged_rules.length ? (
            <ul className="mt-2 text-[13px]" aria-label="Edits users said changed the meaning">
              {a.flagged_rules.map((r) => (
                <li key={r.rule_id} className="flex justify-between border-b border-border py-1">
                  <span className="font-mono text-[12px]">{r.rule_id}</span>
                  <span className="font-mono tabular-nums">{r.flags}</span>
                </li>
              ))}
            </ul>
          ) : null}
          <h3 className="mt-6 text-[13px] font-medium">Meaning check on the labelled set</h3>
          <p className="mt-1 max-w-2xl text-[12px] text-fg-subtle">{a.evaluation.note}</p>
          <dl className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4" data-testid="eval-summary">
            <div>
              <dt className="text-[12px] text-fg-subtle">Changes caught</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">
                {a.evaluation.caught}/{a.evaluation.changed}
              </dd>
            </div>
            <div>
              <dt className="text-[12px] text-fg-subtle">False alarms</dt>
              <dd className="mt-0.5 font-mono text-lg tabular-nums">
                {a.evaluation.false_alarms}/{a.evaluation.same}
              </dd>
            </div>
          </dl>
          <ul className="mt-3 grid gap-x-6 text-[13px] sm:grid-cols-2" aria-label="Caught by kind of change">
            {a.evaluation.by_change.map((c) => (
              <li key={c.change} className="flex justify-between border-b border-border py-1">
                <span>{c.change}</span>
                <span className={c.caught === c.total ? "font-mono tabular-nums" : "font-mono text-warning tabular-nums"}>
                  {c.caught}/{c.total}
                </span>
              </li>
            ))}
          </ul>
          {a.evaluation.wrong.length ? (
            <details className="mt-3 text-[13px]">
              <summary className="cursor-pointer text-fg-muted">Cases the check gets wrong ({a.evaluation.wrong.length})</summary>
              <ul className="mt-2 flex flex-col gap-1.5">
                {a.evaluation.wrong.map((w) => (
                  <li key={w.id}>
                    <span className="font-mono text-[12px] text-fg-subtle">{w.id}</span>{" "}
                    {w.label === "changed" ? "missed" : "false alarm"}: “{w.original}” → “{w.rewrite}”
                    {w.issues.length ? <span className="text-fg-muted"> ({w.issues.join("; ")})</span> : null}
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
        </>
      ) : null}
    </section>
  );
}

export function BetaAdmin() {
  return (
    <>
      <Invites />
      <FeedbackInbox />
      <Metrics />
    </>
  );
}
