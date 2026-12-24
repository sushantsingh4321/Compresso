"use client";

import type {
  DeleteAccountRequest,
  OAuthProvidersOut,
  PrivacySettingsOut,
  SignInMethodsOut,
} from "@compresso/shared-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export const OAUTH_ERRORS: Record<string, string> = {
  not_configured: "That sign-in provider is not configured on this server.",
  state_mismatch: "The sign-in link expired or was opened in another browser. Try again.",
  state_expired: "The sign-in took too long. Try again.",
  denied: "Sign-in was cancelled at the provider.",
  provider_error: "The provider returned an error. Try again.",
  provider_unreachable: "Couldn't reach the provider. Try again.",
  exchange_failed: "The provider didn't accept the sign-in. Try again.",
  no_verified_email: "The provider account has no verified email address, which Compresso needs.",
  account_exists:
    "An account with this email already exists. Sign in with your password, then link the provider in Settings.",
  identity_in_use: "That provider account is already linked to a different Compresso account.",
  account_inactive: "This account is not active.",
  invite_required: "Compresso is in private beta: creating an account needs an invitation link.",
  invite_invalid: "That invitation can't be used: it may have expired, been used or been withdrawn.",
};

export function oauthErrorMessage(code: string | null): string | null {
  if (!code) return null;
  return OAUTH_ERRORS[code] ?? "Sign-in with the provider failed. Try again.";
}

export function oauthStartUrl(provider: string, next: string, invite?: string | null): string {
  const url = `/api/v1/auth/oauth/${provider}/start?next=${encodeURIComponent(next)}`;
  return invite ? `${url}&invite=${encodeURIComponent(invite)}` : url;
}

export function useOAuthProviders() {
  return useQuery({
    queryKey: ["oauth", "providers"],
    queryFn: () => api<OAuthProvidersOut>("/auth/oauth/providers"),
    staleTime: 5 * 60_000,
  });
}

export function useSignInMethods() {
  return useQuery({ queryKey: ["oauth", "linked"], queryFn: () => api<SignInMethodsOut>("/auth/oauth/linked") });
}

export function useUnlink() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (provider: string) => api<void>(`/auth/oauth/${provider}`, { method: "DELETE" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["oauth", "linked"] }),
  });
}

export function usePrivacy() {
  return useQuery({ queryKey: ["privacy"], queryFn: () => api<PrivacySettingsOut>("/account/privacy") });
}

export function useSetRetention() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (days: number | null) =>
      api<PrivacySettingsOut>("/account/privacy", { method: "PUT", json: { history_retention_days: days } }),
    onSuccess: (data) => {
      client.setQueryData(["privacy"], data);
      return client.invalidateQueries({ queryKey: ["history"] });
    },
  });
}

export function useDeleteAccount() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: DeleteAccountRequest) => api<void>("/account/delete", { method: "POST", json: body }),
    onSuccess: () => client.clear(),
  });
}
