"use client";

import { useQuery, type QueryClient } from "@tanstack/react-query";
import {
  fetchBom,
  fetchBomCompleteness,
  fetchBomProcurementPreview,
  fetchBomTemplates,
  fetchBoms,
  fetchRateCatalog,
  type BomListFilters,
  type RateCatalogFilters,
} from "./api";

export const bomKeys = {
  templates: ["bom-templates"] as const,
  rateCatalog: (filters: RateCatalogFilters = {}) => ["bom-rate-catalog", filters] as const,
  list: (filters: BomListFilters = {}) => ["bom-list", filters] as const,
  detail: (id: number, includeStock = false) => ["bom-detail", id, includeStock] as const,
  completeness: (id: number) => ["bom-completeness", id] as const,
  procurement: (id: number) => ["bom-procurement", id] as const,
};

export function useBomTemplates() {
  return useQuery({ queryKey: bomKeys.templates, queryFn: fetchBomTemplates, staleTime: 10 * 60_000 });
}

export function useRateCatalog(filters: RateCatalogFilters = {}, enabled = true) {
  return useQuery({
    queryKey: bomKeys.rateCatalog(filters),
    queryFn: () => fetchRateCatalog(filters),
    enabled,
  });
}

export function useBoms(filters: BomListFilters = {}, enabled = true) {
  return useQuery({
    queryKey: bomKeys.list(filters),
    queryFn: () => fetchBoms(filters),
    enabled,
  });
}

export function useBom(id: number, includeStock = false) {
  return useQuery({
    queryKey: bomKeys.detail(id, includeStock),
    queryFn: () => fetchBom(id, includeStock),
    enabled: id > 0,
  });
}

export function useBomCompleteness(id: number, enabled = false) {
  return useQuery({
    queryKey: bomKeys.completeness(id),
    queryFn: () => fetchBomCompleteness(id),
    enabled: enabled && id > 0,
  });
}

export function useBomProcurementPreview(id: number, enabled = false) {
  return useQuery({
    queryKey: bomKeys.procurement(id),
    queryFn: () => fetchBomProcurementPreview(id),
    enabled: enabled && id > 0,
  });
}

export function refreshBom(queryClient: QueryClient, id?: number) {
  const keys: readonly (readonly unknown[])[] = [
    ["bom-list"],
    ["bom-rate-catalog"],
    ...(id
      ? [
          ["bom-detail", id],
          ["bom-completeness", id],
          ["bom-procurement", id],
        ]
      : [["bom-detail"]]),
  ];
  return Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}
