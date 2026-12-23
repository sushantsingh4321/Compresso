"use client";

import type { ApiKeyListOut, ApiKeyOut, CreatedKeyOut, CreateKeyRequest, UsageOut } from "@compresso/shared-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export function useKeys() {
  return useQuery({ queryKey: ["developer", "keys"], queryFn: () => api<ApiKeyListOut>("/developer/keys") });
}

export function useUsage(days: number) {
  return useQuery({
    queryKey: ["developer", "usage", days],
    queryFn: () => api<UsageOut>(`/developer/usage?days=${days}`),
  });
}

export function useCreateKey() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateKeyRequest) => api<CreatedKeyOut>("/developer/keys", { method: "POST", json: body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["developer", "keys"] }),
  });
}

export function useRevokeKey() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<ApiKeyOut>(`/developer/keys/${id}/revoke`, { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["developer"] }),
  });
}

/** Endpoints that accept an API key, as implemented by the API. */
export const KEY_ENDPOINTS = [
  { method: "POST", path: "/api/v1/analyze", what: "Token counts and word attribution per model" },
  { method: "POST", path: "/api/v1/optimize/text", what: "Suggested edits for text" },
  { method: "POST", path: "/api/v1/optimize/prompt", what: "Suggested edits for a prompt" },
  { method: "POST", path: "/api/v1/verify", what: "Check a rewrite against the original" },
  { method: "POST", path: "/api/v1/compare", what: "Counts and input cost across models" },
] as const;

export const PUBLIC_ENDPOINTS = ["GET /api/v1/models", "GET /api/v1/pricing", "GET /api/v1/optimize/capabilities"] as const;
