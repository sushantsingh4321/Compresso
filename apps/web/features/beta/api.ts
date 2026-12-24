"use client";

import type {
  AccuracyOut,
  AdminFeedbackListOut,
  AdminFeedbackOut,
  CreateInviteRequest,
  FeedbackOut,
  FeedbackRequest,
  InviteCreatedOut,
  InviteListOut,
  InviteOut,
  OnboardingOut,
  SavingsOut,
  SignupModeOut,
} from "@compresso/shared-contracts";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export function useSignupMode() {
  return useQuery({
    queryKey: ["signup-mode"],
    queryFn: () => api<SignupModeOut>("/auth/signup-mode"),
    staleTime: 5 * 60_000,
  });
}

export function useSendFeedback() {
  return useMutation({
    mutationFn: (body: FeedbackRequest) => api<FeedbackOut>("/feedback", { method: "POST", json: body }),
  });
}

export function useOnboarding() {
  return useQuery({ queryKey: ["onboarding"], queryFn: () => api<OnboardingOut>("/onboarding") });
}

export function useSetOnboarding() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (dismissed: boolean) => api<OnboardingOut>("/onboarding", { method: "PUT", json: { dismissed } }),
    onSuccess: (data) => qc.setQueryData(["onboarding"], data),
  });
}

// --- administration -----------------------------------------------------------------------

export function useInvites() {
  return useQuery({ queryKey: ["admin", "invites"], queryFn: () => api<InviteListOut>("/admin/invites") });
}

export function useCreateInvite() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateInviteRequest) => api<InviteCreatedOut>("/admin/invites", { method: "POST", json: body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "invites"] }),
  });
}

export function useRevokeInvite() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<InviteOut>(`/admin/invites/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "invites"] }),
  });
}

export function useAdminFeedback(status: string, kind: string, offset: number) {
  const params = new URLSearchParams({ limit: "25", offset: String(offset) });
  if (status) params.set("status", status);
  if (kind) params.set("kind", kind);
  return useQuery({
    queryKey: ["admin", "feedback", status, kind, offset],
    queryFn: () => api<AdminFeedbackListOut>(`/admin/feedback?${params}`),
    placeholderData: keepPreviousData,
  });
}

export function useUpdateFeedback() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api<AdminFeedbackOut>(`/admin/feedback/${id}`, { method: "PATCH", json: { status } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "feedback"] }),
  });
}

export function useSavings(days: number) {
  return useQuery({
    queryKey: ["admin", "savings", days],
    queryFn: () => api<SavingsOut>(`/admin/metrics/savings?days=${days}`),
    placeholderData: keepPreviousData,
  });
}

export function useAccuracy(days: number) {
  return useQuery({
    queryKey: ["admin", "accuracy", days],
    queryFn: () => api<AccuracyOut>(`/admin/metrics/accuracy?days=${days}`),
    placeholderData: keepPreviousData,
  });
}
