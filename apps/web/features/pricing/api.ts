"use client";

import type { CompareOut, PricingOut } from "@compresso/shared-contracts";
import { useQuery } from "@tanstack/react-query";

import { useDebounced } from "@/features/tokens/api";
import { api } from "@/lib/api";

export function usePricing() {
  return useQuery({
    queryKey: ["pricing"],
    queryFn: () => api<PricingOut>("/pricing"),
    staleTime: 60 * 60_000,
  });
}

/** Counts of a text and its rewrite with each model's own tokenizer. */
export function useCompare(original: string, optimized: string, models: readonly string[]) {
  const debounced = useDebounced(optimized, 400);
  const sorted = [...models].sort();
  return useQuery({
    queryKey: ["compare", original, debounced, sorted],
    queryFn: ({ signal }) =>
      api<CompareOut>("/compare", {
        method: "POST",
        json: { original, optimized: debounced, models: sorted },
        signal,
      }),
    enabled: sorted.length > 0 && original.length > 0,
    staleTime: Infinity,
    gcTime: 60_000,
    placeholderData: (prev) => prev,
  });
}
