"use client";

import { useQuery, type QueryClient } from "@tanstack/react-query";
import { fetchPlanBlocks, fetchPlanItems, fetchPlanSummary, type BudgetPlanItemFilters } from "./api";

export const planKeys = {
  summary: ["finance-plan-summary"] as const,
  blocks: ["finance-plan-blocks"] as const,
  items: (filters: BudgetPlanItemFilters = {}) => ["finance-plan-items", filters] as const,
};

export function usePlanSummary(enabled = true) {
  return useQuery({ queryKey: planKeys.summary, queryFn: fetchPlanSummary, enabled });
}

export function usePlanBlocks(enabled = true) {
  return useQuery({ queryKey: planKeys.blocks, queryFn: fetchPlanBlocks, enabled });
}

export function usePlanItems(filters: BudgetPlanItemFilters = {}, enabled = true) {
  return useQuery({ queryKey: planKeys.items(filters), queryFn: () => fetchPlanItems(filters), enabled });
}

export function refreshPlan(queryClient: QueryClient) {
  return Promise.all(
    ["finance-plan-summary", "finance-plan-blocks", "finance-plan-items"].map((key) =>
      queryClient.invalidateQueries({ queryKey: [key] }),
    ),
  );
}
