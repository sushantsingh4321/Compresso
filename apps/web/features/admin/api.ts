"use client";

import type {
  AdminOverviewOut,
  AdminUserListOut,
  AdminUserOut,
  AdminUserUpdate,
  AuditListOut,
  ErrorsOut,
  HealthOut,
} from "@compresso/shared-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export const ADMIN_PAGE_SIZE = 25;

export function useAdminOverview() {
  return useQuery({ queryKey: ["admin", "overview"], queryFn: () => api<AdminOverviewOut>("/admin/overview"), retry: false });
}

export function useAdminUsers(query: string, page: number) {
  const q = query ? `&query=${encodeURIComponent(query)}` : "";
  return useQuery({
    queryKey: ["admin", "users", query, page],
    queryFn: () => api<AdminUserListOut>(`/admin/users?limit=${ADMIN_PAGE_SIZE}&offset=${page * ADMIN_PAGE_SIZE}${q}`),
    placeholderData: (prev) => prev,
  });
}

export function useAudit() {
  return useQuery({ queryKey: ["admin", "audit"], queryFn: () => api<AuditListOut>("/admin/audit?limit=50") });
}

export function useUpdateUser() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: AdminUserUpdate & { id: string }) =>
      api<AdminUserOut>(`/admin/users/${id}`, { method: "PATCH", json: body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["admin"] }),
  });
}

export function useHealth() {
  return useQuery({
    queryKey: ["admin", "health"],
    queryFn: () => api<HealthOut>("/admin/health"),
    refetchInterval: 30_000,
  });
}

export function useErrorGroups(days: number) {
  return useQuery({ queryKey: ["admin", "errors", days], queryFn: () => api<ErrorsOut>(`/admin/errors?days=${days}`) });
}
