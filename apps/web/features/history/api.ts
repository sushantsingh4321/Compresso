"use client";

import type { HistorySummaryOut, RunListOut, RunOut, SaveRunRequest } from "@compresso/shared-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export const HISTORY_PAGE_SIZE = 25;

export function useHistory(page: number, projectId?: string) {
  const project = projectId ? `&project_id=${encodeURIComponent(projectId)}` : "";
  return useQuery({
    queryKey: ["history", "list", page, projectId ?? null],
    queryFn: () =>
      api<RunListOut>(`/history?limit=${HISTORY_PAGE_SIZE}&offset=${page * HISTORY_PAGE_SIZE}${project}`),
    placeholderData: (prev) => prev,
  });
}

export function useRun(id: string) {
  return useQuery({ queryKey: ["history", "run", id], queryFn: () => api<RunOut>(`/history/${id}`), retry: false });
}

export function useHistorySummary() {
  return useQuery({ queryKey: ["history", "summary"], queryFn: () => api<HistorySummaryOut>("/history/summary") });
}

function useInvalidateHistory() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: ["history"] });
}

export function useSaveRun() {
  const invalidate = useInvalidateHistory();
  return useMutation({
    mutationFn: (body: SaveRunRequest) => api<RunOut>("/history", { method: "POST", json: body }),
    onSuccess: invalidate,
  });
}

export function useDeleteRun() {
  const invalidate = useInvalidateHistory();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/history/${id}`, { method: "DELETE" }),
    onSuccess: invalidate,
  });
}

export function useDeleteAll() {
  const invalidate = useInvalidateHistory();
  return useMutation({
    mutationFn: () => api<void>("/history", { method: "DELETE" }),
    onSuccess: invalidate,
  });
}
