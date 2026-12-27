"use client";

import { useQuery, type QueryClient } from "@tanstack/react-query";
import {
  fetchPlanBlocks,
  fetchPlanItems,
  fetchPlanSeasons,
  fetchPlanSummary,
  fetchPurchasePlan,
  fetchPurchasesWithoutLine,
  type BudgetPlanItemFilters,
} from "./api";

export const planKeys = {
  seasons: ["finance-plan-seasons"] as const,
  summary: (season?: number) => ["finance-plan-summary", season ?? "current"] as const,
  blocks: (season?: number) => ["finance-plan-blocks", season ?? "current"] as const,
  items: (filters: BudgetPlanItemFilters = {}) => ["finance-plan-items", filters] as const,
  purchase: (id: number) => ["finance-plan-purchase", id] as const,
  withoutLine: (season: number) => ["finance-plan-purchases", season] as const,
};

export function usePlanSeasons(enabled = true) {
  return useQuery({ queryKey: planKeys.seasons, queryFn: fetchPlanSeasons, enabled });
}

/** `season`: a season id; without it, the current season. */
export function usePlanSummary(season?: number, enabled = true) {
  return useQuery({ queryKey: planKeys.summary(season), queryFn: () => fetchPlanSummary(season), enabled });
}

export function usePlanBlocks(season?: number, enabled = true) {
  return useQuery({ queryKey: planKeys.blocks(season), queryFn: () => fetchPlanBlocks(season), enabled });
}

export function usePlanItems(filters: BudgetPlanItemFilters = {}, enabled = true) {
  return useQuery({ queryKey: planKeys.items(filters), queryFn: () => fetchPlanItems(filters), enabled });
}

export function usePurchasePlan(purchaseId: number, enabled = true) {
  return useQuery({
    queryKey: planKeys.purchase(purchaseId),
    queryFn: () => fetchPurchasePlan(purchaseId),
    enabled,
  });
}

export function usePurchasesWithoutLine(season: number) {
  return useQuery({ queryKey: planKeys.withoutLine(season), queryFn: () => fetchPurchasesWithoutLine(season) });
}

export function refreshPlan(queryClient: QueryClient) {
  return Promise.all(
    [
      "finance-plan-seasons",
      "finance-plan-summary",
      "finance-plan-blocks",
      "finance-plan-items",
      "finance-plan-purchase",
      "finance-plan-purchases",
    ].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
  );
}
