"use client";

import { useQuery, type QueryClient } from "@tanstack/react-query";
import { refreshWork } from "@/features/work/queries";
import {
  fetchMemberSubsystemHistory,
  fetchMySubsystems,
  fetchSubsystemDetail,
  fetchSubsystemMembers,
  fetchSubsystemStatusHistory,
  fetchSubsystemStepsConfig,
  fetchSubsystemsList,
  fetchSubsystemTree,
  type SubsystemFilters,
} from "./api";

export const subsystemKeys = {
  all: ["subsystems-engine"] as const,
  list: (filters: Omit<SubsystemFilters, "page"> = {}) => ["subsystems-engine", "list", filters] as const,
  tree: (filters: { project?: number; org_unit?: number } = {}) => ["subsystems-engine", "tree", filters] as const,
  mine: (includeComplete: boolean) => ["subsystems-engine", "mine", includeComplete] as const,
  detail: (id: number) => ["subsystems-engine", "detail", id] as const,
  history: (id: number) => ["subsystems-engine", "history", id] as const,
  steps: (id: number) => ["subsystems-engine", "steps", id] as const,
  members: (id: number, includeInactive: boolean) => ["subsystems-engine", "members", id, includeInactive] as const,
  memberHistory: (memberId: number) => ["subsystems-engine", "member-history", memberId] as const,
};

export function useSubsystemsList(filters: Omit<SubsystemFilters, "page"> = {}, enabled = true) {
  return useQuery({
    queryKey: subsystemKeys.list(filters),
    queryFn: () => fetchSubsystemsList(filters),
    enabled,
  });
}

export function useSubsystemTree(filters: { project?: number; org_unit?: number } = {}, enabled = true) {
  return useQuery({
    queryKey: subsystemKeys.tree(filters),
    queryFn: () => fetchSubsystemTree(filters),
    enabled,
  });
}

export function useMySubsystems(includeComplete = false, enabled = true) {
  return useQuery({
    queryKey: subsystemKeys.mine(includeComplete),
    queryFn: () => fetchMySubsystems(includeComplete),
    enabled,
  });
}

export function useSubsystemDetail(id: number) {
  return useQuery({
    queryKey: subsystemKeys.detail(id),
    queryFn: () => fetchSubsystemDetail(id),
    enabled: id > 0,
  });
}

export function useSubsystemStatusHistory(id: number) {
  return useQuery({
    queryKey: subsystemKeys.history(id),
    queryFn: () => fetchSubsystemStatusHistory(id),
    enabled: id > 0,
  });
}

export function useSubsystemStepsConfig(id: number) {
  return useQuery({
    queryKey: subsystemKeys.steps(id),
    queryFn: () => fetchSubsystemStepsConfig(id),
    enabled: id > 0,
  });
}

export function useSubsystemMembers(id: number, includeInactive = false) {
  return useQuery({
    queryKey: subsystemKeys.members(id, includeInactive),
    queryFn: () => fetchSubsystemMembers(id, includeInactive),
    enabled: id > 0,
  });
}

export function useMemberSubsystemHistory(memberId: number) {
  return useQuery({
    queryKey: subsystemKeys.memberHistory(memberId),
    queryFn: () => fetchMemberSubsystemHistory(memberId),
    enabled: memberId > 0,
  });
}

export function refreshSubsystems(queryClient: QueryClient) {
  return Promise.all([queryClient.invalidateQueries({ queryKey: subsystemKeys.all }), refreshWork(queryClient)]);
}
