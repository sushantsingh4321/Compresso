"use client";

import type { AdminUserOut } from "@compresso/shared-contracts";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { Spinner } from "@/components/ui/spinner";
import { useSession } from "@/features/auth/session";
import { BetaAdmin } from "@/features/beta/admin-beta";
import { formatWhen } from "@/features/history/verdict";
import { usePlan } from "@/features/plans/api";
import { ApiError } from "@/lib/api";

import { OperationsAdmin } from "./operations";
import { ADMIN_PAGE_SIZE, useAdminOverview, useAdminUsers, useAudit, useUpdateUser } from "./api";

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

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <dt className="text-[12px] text-fg-subtle">{label}</dt>
      <dd className="mt-0.5 font-mono text-lg tabular-nums">{value.toLocaleString()}</dd>
    </div>
  );
}

function Overview() {
  const o = useAdminOverview();
  const plan = usePlan();
  if (!o.data) return o.isError ? <p className="text-sm text-danger">{errorText(o.error)}</p> : <Spinner className="size-4" />;
  const labels = Object.fromEntries((plan.data?.meters ?? []).map((m) => [m.metric, m.label]));
  const d = o.data;
  return (
    <section aria-labelledby="overview">
      <Heading id="overview">Server</Heading>
      <dl className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Stat label="Users" value={d.users} />
        <Stat label="Suspended" value={d.suspended_users} />
        <Stat label="New in 30 days" value={d.new_users_30d} />
        <Stat label="Administrators" value={d.admins} />
        <Stat label="Saved results" value={d.saved_results} />
        <Stat label="Active API keys" value={d.active_api_keys} />
        {Object.entries(d.workspaces_by_plan).map(([p, n]) => (
          <Stat key={p} label={`Workspaces on ${p}`} value={n} />
        ))}
      </dl>
      <h3 className="mt-6 text-[13px] font-medium">Metered use in {d.period} (UTC), all workspaces</h3>
      {Object.keys(d.usage_this_period).length === 0 ? (
        <p className="mt-1 text-[13px] text-fg-muted">Nothing metered yet this month.</p>
      ) : (
        <ul className="mt-2 grid gap-x-6 gap-y-1 text-[13px] sm:grid-cols-2">
          {Object.entries(d.usage_this_period).map(([m, n]) => (
            <li key={m} className="flex justify-between border-b border-border py-1">
              <span>{labels[m] ?? m}</span>
              <span className="font-mono tabular-nums">{n.toLocaleString()}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function UserRow({ user, self, plans }: { user: AdminUserOut; self: boolean; plans: { id: string; name: string }[] }) {
  const update = useUpdateUser();
  const suspended = user.status === "suspended";
  return (
    <tr className="border-b border-border align-top">
      <td className="py-2 pr-4">
        <span className="block">{user.email}</span>
        <span className="text-[12px] text-fg-subtle">
          joined {formatWhen(user.created_at)}
          {user.is_admin ? " · admin" : ""}
        </span>
        {update.isError ? <span className="block text-[12px] text-danger">{errorText(update.error)}</span> : null}
      </td>
      <td className="py-2 pr-4">
        <Badge tone={suspended ? "danger" : "success"}>{user.status}</Badge>
      </td>
      <td className="py-2 pr-4">
        <select
          aria-label={`Plan for ${user.email}`}
          value={user.plan ?? ""}
          disabled={update.isPending || user.plan == null}
          onChange={(e) => update.mutate({ id: user.id, plan: e.target.value })}
          className="h-7 rounded-md border border-border bg-surface px-1.5 text-[12px] text-fg"
        >
          {plans.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </td>
      <td className="py-2 pr-4 text-right font-mono tabular-nums">{user.saved_results.toLocaleString()}</td>
      <td className="py-2 pr-4 text-right font-mono tabular-nums">{user.usage_this_period.toLocaleString()}</td>
      <td className="py-2 text-right">
        {self ? (
          <span className="text-[12px] text-fg-subtle">you</span>
        ) : (
          <Button
            size="sm"
            variant={suspended ? "secondary" : "danger"}
            loading={update.isPending}
            onClick={() => update.mutate({ id: user.id, status: suspended ? "active" : "suspended" })}
          >
            {suspended ? "Reactivate" : "Suspend"}
          </Button>
        )}
      </td>
    </tr>
  );
}

function Users() {
  const plans = useAdminOverview().data?.plans ?? [];
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const users = useAdminUsers(query, page);
  const me = useSession().data?.user.id;
  const total = users.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / ADMIN_PAGE_SIZE));
  return (
    <section aria-labelledby="users" className="mt-10">
      <div className="flex flex-wrap items-center gap-3">
        <Heading id="users">Users</Heading>
        <input
          type="search"
          aria-label="Search users"
          placeholder="Search by email or name"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setPage(0);
          }}
          className="h-8 w-64 rounded-md border border-border bg-surface px-2.5 text-[13px]"
        />
        <span className="text-[12px] text-fg-muted">{total.toLocaleString()} found</span>
      </div>
      <p className="mt-2 text-[12px] text-fg-subtle">
        Administrators see account details and counts, not saved texts. Suspending signs the person out everywhere and
        stops their API keys. Every change is recorded in the audit log.
      </p>
      {users.isError ? <p className="mt-3 text-sm text-danger">{errorText(users.error)}</p> : null}
      {users.data ? (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[640px] text-[13px]" aria-label="Users">
            <thead className="text-left text-[12px] text-fg-subtle">
              <tr className="border-b border-border">
                <th className="py-2 pr-4 font-normal">Account</th>
                <th className="py-2 pr-4 font-normal">Status</th>
                <th className="py-2 pr-4 font-normal">Plan</th>
                <th className="py-2 pr-4 text-right font-normal">Saved</th>
                <th className="py-2 pr-4 text-right font-normal">Uses this month</th>
                <th className="py-2 font-normal">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {users.data.items.map((u) => (
                <UserRow key={u.id} user={u} self={u.id === me} plans={plans} />
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Spinner className="mt-3 size-4" />
      )}
      {pages > 1 ? (
        <div className="mt-2 flex items-center gap-3 text-[12px] text-fg-muted">
          <Button size="sm" variant="ghost" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
            Previous
          </Button>
          Page {page + 1} of {pages}
          <Button size="sm" variant="ghost" disabled={page >= pages - 1} onClick={() => setPage((p) => p + 1)}>
            Next
          </Button>
        </div>
      ) : null}
    </section>
  );
}

function describe(action: string, details: Record<string, unknown>): string {
  const from = details.from == null ? "" : `${String(details.from)} → `;
  if (action === "workspace.plan") return `Plan ${from}${String(details.to)}`;
  if (action === "user.status") return `Status ${from}${String(details.to)}`;
  if (action === "user.admin") return details.to ? "Made administrator" : "Administrator rights removed";
  if (action === "invite.create") return "Invitation created";
  if (action === "invite.revoke") return "Invitation withdrawn";
  if (action === "feedback.status") return `Feedback ${from}${String(details.to)}`;
  if (action === "credential.add") return "Provider key added";
  if (action === "credential.replace") return "Provider key replaced";
  if (action === "credential.delete") return "Provider key removed";
  return action;
}

function Audit() {
  const audit = useAudit();
  return (
    <section aria-labelledby="audit" className="mt-10">
      <Heading id="audit">Audit log</Heading>
      {audit.isError ? <p className="mt-3 text-sm text-danger">{errorText(audit.error)}</p> : null}
      {audit.data && audit.data.items.length === 0 ? <p className="mt-3 text-sm text-fg-muted">No administrative changes yet.</p> : null}
      {audit.data && audit.data.items.length > 0 ? (
        <ul className="mt-3 text-[13px]" aria-label="Audit events">
          {audit.data.items.map((e) => (
            <li key={e.id} className="flex flex-wrap gap-x-3 border-b border-border py-1.5">
              <span className="text-fg-subtle">{formatWhen(e.created_at)}</span>
              <span>{describe(e.action, e.details)}</span>
              <span className="font-mono text-[12px] text-fg-muted">
                {e.target_type} {e.target_id.slice(0, 8)}
              </span>
              <span className="text-fg-muted">by {e.actor_email ?? (e.details.via === "cli" ? "command line" : "deleted account")}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

const SECTIONS = [
  { value: "accounts", label: "Accounts" },
  { value: "beta", label: "Private beta" },
  { value: "operations", label: "Operations" },
] as const;

export function AdminView() {
  const session = useSession();
  const [section, setSection] = useState<(typeof SECTIONS)[number]["value"]>("accounts");
  if (!session.data) return null;
  if (!session.data.user.is_admin) {
    return (
      <p className="max-w-xl px-6 py-6 text-sm leading-relaxed text-fg-muted">
        This page is for administrators of this Compresso server. An operator grants access from the server with{" "}
        <code className="font-mono text-[12px]">python -m scripts.set_admin EMAIL</code>.
      </p>
    );
  }
  return (
    <div className="max-w-5xl px-6 py-6">
      <Segmented label="Section" options={SECTIONS} value={section} onChange={setSection} className="mb-6" />
      {section === "accounts" ? (
        <>
          <Overview />
          <Users />
          <Audit />
        </>
      ) : section === "beta" ? (
        <BetaAdmin />
      ) : (
        <OperationsAdmin />
      )}
    </div>
  );
}
