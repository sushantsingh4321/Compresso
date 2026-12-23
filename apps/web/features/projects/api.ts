"use client";

import type { ProjectIn, ProjectListOut, ProjectOut, ProjectUpdate, RunOut } from "@compresso/shared-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export function useProjects() {
  return useQuery({ queryKey: ["projects"], queryFn: () => api<ProjectListOut>("/projects") });
}

function useInvalidate() {
  const client = useQueryClient();
  return () => Promise.all([client.invalidateQueries({ queryKey: ["projects"] }), client.invalidateQueries({ queryKey: ["history"] })]);
}

export function useCreateProject() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: ProjectIn) => api<ProjectOut>("/projects", { method: "POST", json: body }),
    onSuccess: invalidate,
  });
}

export function useUpdateProject() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, ...body }: ProjectUpdate & { id: string }) =>
      api<ProjectOut>(`/projects/${id}`, { method: "PATCH", json: body }),
    onSuccess: invalidate,
  });
}

export function useDeleteProject() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/projects/${id}`, { method: "DELETE" }),
    onSuccess: invalidate,
  });
}

export function useAssignProject() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ runId, projectId }: { runId: string; projectId: string | null }) =>
      api<RunOut>(`/history/${runId}/project`, { method: "PUT", json: { project_id: projectId } }),
    onSuccess: invalidate,
  });
}
