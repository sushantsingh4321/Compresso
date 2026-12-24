"use client";

import type { PublicPlansOut, SupportOut } from "@compresso/shared-contracts";
import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";

export function usePublicPlans() {
  return useQuery({
    queryKey: ["public-plans"],
    queryFn: () => api<PublicPlansOut>("/plans"),
    staleTime: 5 * 60_000,
  });
}

export function useSupport() {
  return useQuery({
    queryKey: ["support"],
    queryFn: () => api<SupportOut>("/support"),
    staleTime: 5 * 60_000,
  });
}
