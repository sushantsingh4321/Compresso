"use client";

import type { AnalyzeOut, AnalyzeRequest, ModelOut, ModelsOut } from "@compresso/shared-contracts";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";

export function useModels() {
  return useQuery({
    queryKey: ["models"],
    queryFn: () => api<ModelsOut>("/models"),
    staleTime: 5 * 60_000,
  });
}

export function analyze(body: AnalyzeRequest, signal?: AbortSignal) {
  return api<AnalyzeOut>("/analyze", { method: "POST", json: body, signal });
}

export function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}

/**
 * Live analysis for the selected model. Runs automatically only for tokenizers that run
 * on Compresso's server; provider-reported models (which send text to a third party)
 * run only when `providerConsent` is true for the current text.
 */
export function useAnalysis(text: string, model: ModelOut | undefined, providerConsent: boolean) {
  const debounced = useDebounced(text, 450);
  const local = model?.count_kind === "exact_local";
  const enabled =
    !!model && model.availability === "available" && debounced.length > 0 && (local || providerConsent);
  const query = useQuery({
    queryKey: ["analyze", model?.id, debounced],
    queryFn: ({ signal }) =>
      analyze({ text: debounced, models: [model!.id], include_tokens: true, include_insights: true }, signal),
    enabled,
    staleTime: Infinity,
    gcTime: 60_000,
    placeholderData: (prev) => (prev && prev.results[0]?.model_id === model?.id ? prev : undefined),
  });
  return { ...query, pendingInput: debounced !== text, enabled };
}

export const PROVIDER_LABEL: Record<ModelOut["provider"], string> = {
  openai: "OpenAI",
  anthropic: "Anthropic",
  google: "Google",
  meta: "Meta",
};
