"use client";

import { keepPreviousData, useQuery, type QueryClient } from "@tanstack/react-query";
import { refreshFinance } from "../queries";
import {
  fetchCandidates,
  fetchSponsor,
  fetchSponsorPacks,
  fetchSponsors,
  fetchSponsorSummary,
  type SponsorFilters,
  type SponsorLinkKind,
  type SponsorQuery,
} from "./api";

/** Cache keys of the sponsors, all under the same first word. */
export const sponsorKeys = {
  all: ["finance-sponsors"] as const,
  list: (query: SponsorQuery) => ["finance-sponsors", "list", query] as const,
  summary: (filters: SponsorFilters) => ["finance-sponsors", "summary", filters] as const,
  one: (id: number) => ["finance-sponsors", "one", id] as const,
  packs: ["finance-sponsors", "packs"] as const,
  candidates: (kind: SponsorLinkKind, search: string) => ["finance-sponsors", "candidates", kind, search] as const,
};

/** The former page stays while the next one is read. */
export function useSponsors(query: SponsorQuery, enabled = true) {
  return useQuery({
    queryKey: sponsorKeys.list(query),
    queryFn: () => fetchSponsors(query),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useSponsorSummary(filters: SponsorFilters, enabled = true) {
  return useQuery({
    queryKey: sponsorKeys.summary(filters),
    queryFn: () => fetchSponsorSummary(filters),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useSponsor(id: number) {
  return useQuery({ queryKey: sponsorKeys.one(id), queryFn: () => fetchSponsor(id), enabled: id > 0 });
}

export function useSponsorPacks(enabled = true) {
  return useQuery({ queryKey: sponsorKeys.packs, queryFn: fetchSponsorPacks, enabled });
}

export function useCandidates(kind: SponsorLinkKind, search: string) {
  return useQuery({
    queryKey: sponsorKeys.candidates(kind, search),
    queryFn: () => fetchCandidates(kind, search),
    placeholderData: keepPreviousData,
  });
}

/** After a change of a sponsor: the pages that name it are read again too. */
export function refreshSponsors(queryClient: QueryClient) {
  return Promise.all([
    refreshFinance(queryClient),
    ...["finance-plan-items", "documents", "document", "document-folders", "equipment-item"].map((key) =>
      queryClient.invalidateQueries({ queryKey: [key] }),
    ),
  ]);
}
