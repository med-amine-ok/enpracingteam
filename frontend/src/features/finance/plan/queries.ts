"use client";

import { useQuery, type QueryClient } from "@tanstack/react-query";
import { fetchPlanBlocks, fetchPlanItems, fetchPlanSummary, type BudgetPlanItemFilters } from "./api";

export const planKeys = {
  summary: ["finance-plan-summary"] as const,
  blocks: ["finance-plan-blocks"] as const,
  items: (filters: BudgetPlanItemFilters = {}) => ["finance-plan-items", filters] as const,
};

export function usePlanSummary() {
  return useQuery({ queryKey: planKeys.summary, queryFn: fetchPlanSummary });
}

export function usePlanBlocks() {
  return useQuery({ queryKey: planKeys.blocks, queryFn: fetchPlanBlocks });
}

export function usePlanItems(filters: BudgetPlanItemFilters = {}) {
  return useQuery({ queryKey: planKeys.items(filters), queryFn: () => fetchPlanItems(filters) });
}

export function refreshPlan(queryClient: QueryClient) {
  return Promise.all(
    ["finance-plan-summary", "finance-plan-blocks", "finance-plan-items"].map((key) =>
      queryClient.invalidateQueries({ queryKey: [key] }),
    ),
  );
}
