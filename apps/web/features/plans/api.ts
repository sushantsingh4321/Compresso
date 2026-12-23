"use client";

import type { PlanUsageOut } from "@compresso/shared-contracts";
import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";

export function usePlan() {
  return useQuery({ queryKey: ["plan"], queryFn: () => api<PlanUsageOut>("/plan") });
}
