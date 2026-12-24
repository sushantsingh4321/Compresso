"use client";

import type { CredentialOut, CredentialsOut } from "@compresso/shared-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export const PROVIDER_LABELS: Record<string, string> = { anthropic: "Anthropic" };

export function useCredentials() {
  return useQuery({ queryKey: ["credentials"], queryFn: () => api<CredentialsOut>("/credentials") });
}

/** Everything whose answer depends on which provider keys are in use. */
function useRefreshProviders() {
  const client = useQueryClient();
  return () =>
    Promise.all(
      [["credentials"], ["optimize-capabilities"], ["models"]].map((queryKey) => client.invalidateQueries({ queryKey })),
    );
}

export function useSetCredential() {
  const refresh = useRefreshProviders();
  return useMutation({
    mutationFn: ({ provider, apiKey }: { provider: string; apiKey: string }) =>
      api<CredentialOut>(`/credentials/${provider}`, { method: "PUT", json: { api_key: apiKey } }),
    onSuccess: refresh,
  });
}

export function useDeleteCredential() {
  const refresh = useRefreshProviders();
  return useMutation({
    mutationFn: (provider: string) => api<void>(`/credentials/${provider}`, { method: "DELETE" }),
    onSuccess: refresh,
  });
}
