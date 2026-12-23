"use client";

import type { ProjectOut } from "@compresso/shared-contracts";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { HistoryView } from "@/features/history/history-view";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

import { useCreateProject, useDeleteProject, useProjects, useUpdateProject } from "./api";

function errorText(error: unknown): string | null {
  if (!error) return null;
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

function CreateProject() {
  const create = useCreateProject();
  return (
    <form
      className="flex items-end gap-2 border-b border-border px-6 py-3"
      onSubmit={(e) => {
        e.preventDefault();
        const form = e.currentTarget;
        const name = String(new FormData(form).get("name") ?? "").trim();
        if (name) create.mutate({ name, description: "" }, { onSuccess: () => form.reset() });
      }}
    >
      <div className="min-w-0 flex-1">
        <TextField
          name="name"
          className="w-full min-w-0"
          label="New project"
          placeholder="Support bot prompts"
          maxLength={120}
          required
          error={errorText(create.error) ?? undefined}
        />
      </div>
      <Button type="submit" size="sm" variant="secondary" loading={create.isPending}>
        Create
      </Button>
    </form>
  );
}

function ProjectHeader({ project, onDeleted }: { project: ProjectOut; onDeleted: () => void }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(project.name);
  const [description, setDescription] = useState(project.description);
  const [confirm, setConfirm] = useState(false);
  const update = useUpdateProject();
  const remove = useDeleteProject();

  if (editing) {
    return (
      <form
        className="flex flex-col gap-3 border-b border-border px-6 py-4"
        onSubmit={(e) => {
          e.preventDefault();
          update.mutate({ id: project.id, name, description }, { onSuccess: () => setEditing(false) });
        }}
      >
        <TextField label="Name" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} error={errorText(update.error) ?? undefined} />
        <TextField label="Description" value={description} maxLength={2000} onChange={(e) => setDescription(e.target.value)} />
        <div className="flex gap-2">
          <Button type="submit" size="sm" variant="primary" loading={update.isPending} disabled={!name.trim()}>
            Save
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(false)}>
            Cancel
          </Button>
        </div>
      </form>
    );
  }
  return (
    <div className="flex flex-wrap items-start gap-3 border-b border-border px-6 py-4">
      <div className="min-w-0 flex-1">
        <h2 className="truncate font-medium">{project.name}</h2>
        {project.description ? <p className="mt-1 text-[13px] text-fg-muted">{project.description}</p> : null}
      </div>
      <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>
        Rename
      </Button>
      {confirm ? (
        <span className="flex items-center gap-1.5">
          <Button size="sm" variant="danger" loading={remove.isPending} onClick={() => remove.mutate(project.id, { onSuccess: onDeleted })}>
            Delete project
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setConfirm(false)}>
            Cancel
          </Button>
        </span>
      ) : (
        <Button size="sm" variant="ghost" onClick={() => setConfirm(true)} title="Its saved results stay in History">
          Delete
        </Button>
      )}
    </div>
  );
}

export function ProjectsView() {
  const projects = useProjects();
  const [selected, setSelected] = useState<string | null>(null);

  if (projects.isPending) {
    return (
      <div className="p-6">
        <Spinner className="size-4" />
      </div>
    );
  }
  if (projects.isError) {
    return <p className="p-6 text-sm text-danger">{errorText(projects.error)}</p>;
  }
  const items = projects.data.items;
  const current = items.find((p) => p.id === selected) ?? null;

  return (
    <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(17rem,1fr)_minmax(0,3fr)]">
      <section aria-label="Projects" className="flex min-h-0 flex-col border-border lg:border-r">
        <CreateProject />
        {items.length === 0 ? (
          <p className="px-6 py-4 text-sm leading-relaxed text-fg-muted">
            Projects group saved results. Create one, then choose it under Project on any result in History.
          </p>
        ) : (
          <ul className="min-h-0 flex-1 overflow-auto">
            {items.map((p) => (
              <li key={p.id} className="border-b border-border">
                <button
                  type="button"
                  onClick={() => setSelected(p.id)}
                  aria-current={selected === p.id || undefined}
                  className={cn("w-full px-6 py-3 text-left transition-colors hover:bg-surface-2", selected === p.id && "bg-surface-2")}
                >
                  <span className="block truncate text-[13px] font-medium">{p.name}</span>
                  <span className="text-[12px] text-fg-muted">
                    {p.runs} saved {p.runs === 1 ? "result" : "results"}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section aria-label="Project" className="flex min-h-0 flex-col">
        {current ? (
          <>
            <ProjectHeader key={current.id + current.updated_at} project={current} onDeleted={() => setSelected(null)} />
            <HistoryView key={current.id} projectId={current.id} />
          </>
        ) : (
          <p className="hidden p-6 text-sm text-fg-muted lg:block">Select a project to see its saved results.</p>
        )}
      </section>
    </div>
  );
}
