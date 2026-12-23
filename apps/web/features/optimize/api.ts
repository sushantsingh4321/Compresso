"use client";

import type {
  CapabilitiesOut,
  OptimizeOut,
  OptimizeRequest,
  VerifyOut,
  VerifyRequest,
} from "@compresso/shared-contracts";
import { useQuery } from "@tanstack/react-query";

import type { OptimizationMode } from "@/features/editor/store";
import { useDebounced } from "@/features/tokens/api";
import { api } from "@/lib/api";

export function useCapabilities() {
  return useQuery({
    queryKey: ["optimize-capabilities"],
    queryFn: () => api<CapabilitiesOut>("/optimize/capabilities"),
    staleTime: 5 * 60_000,
  });
}

export function optimize(mode: OptimizationMode, body: OptimizeRequest) {
  return api<OptimizeOut>(`/optimize/${mode}`, { method: "POST", json: body });
}

export function verify(body: VerifyRequest, signal?: AbortSignal) {
  return api<VerifyOut>("/verify", { method: "POST", json: body, signal });
}

/**
 * Exact token count and checks for the text the user's decisions produce.
 * Runs only when that text differs from the result the server already measured.
 */
export function useRecalculation(
  original: string,
  composed: string,
  baseline: string,
  mode: OptimizationMode,
  modelId: string,
) {
  const debounced = useDebounced(composed, 350);
  const enabled = debounced !== baseline;
  const query = useQuery({
    queryKey: ["verify", modelId, mode, original, debounced],
    queryFn: ({ signal }) => verify({ original, optimized: debounced, mode, model: modelId, use_llm: false }, signal),
    enabled,
    staleTime: Infinity,
    gcTime: 60_000,
  });
  return { ...query, enabled, pending: debounced !== composed };
}
