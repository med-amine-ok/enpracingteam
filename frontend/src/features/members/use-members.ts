"use client";

import { useQuery } from "@tanstack/react-query";
import { liveryOfUnit } from "@/lib/livery";
import {
  fetchDirectoryOrgFilters,
  fetchMemberAdding,
  fetchMemberManage,
  fetchMembers,
  fetchOrgUnitProjectStructure,
  fetchOrgUnits,
  fetchPermissionGroups,
  fetchRoles,
} from "./api";

export const membersQueryKey = ["members"] as const;
export const orgUnitsQueryKey = ["org-units"] as const;
export const directoryOrgFiltersQueryKey = ["org-units", "directory-filters"] as const;
export const orgUnitStructureQueryKey = (id: number | string) => ["org-unit-structure", String(id)] as const;
export const rolesQueryKey = ["roles"] as const;
export const permissionGroupsQueryKey = ["permission-groups"] as const;
export const memberAddingQueryKey = ["member-adding"] as const;
export const memberManageQueryKey = (id: number) => ["member-manage", id] as const;

/** All members, shared by the directory and the org chart (loaded once, kept 5 minutes). */
export function useMembers(enabled = true) {
  return useQuery({ queryKey: membersQueryKey, queryFn: fetchMembers, enabled, staleTime: 5 * 60_000 });
}

/** All org units (they rarely change). */
export function useOrgUnits(enabled = true) {
  return useQuery({ queryKey: orgUnitsQueryKey, queryFn: fetchOrgUnits, enabled, staleTime: 30 * 60_000 });
}

/** Structured unit & sub-unit filter choices for the Directory (invalidated with orgUnitsQueryKey). */
export function useDirectoryOrgFilters(enabled = true) {
  return useQuery({
    queryKey: directoryOrgFiltersQueryKey,
    queryFn: fetchDirectoryOrgFilters,
    enabled,
    staleTime: 30 * 60_000,
  });
}

/** Project-centric structure for Project Department / technical team org-chart pages. */
export function useOrgUnitProjectStructure(id: number | string, enabled = true) {
  return useQuery({
    queryKey: orgUnitStructureQueryKey(id),
    queryFn: () => fetchOrgUnitProjectStructure(id),
    enabled: enabled && Boolean(id),
    staleTime: 2 * 60_000,
  });
}

/** Visible RBAC roles catalog. */
export function useRoles(enabled = true) {
  return useQuery({ queryKey: rolesQueryKey, queryFn: () => fetchRoles(), enabled, staleTime: 5 * 60_000 });
}

/** Read-only catalog of the 7 predefined RBAC permission groups (Club System Admin only). */
export function usePermissionGroups(enabled = true) {
  return useQuery({
    queryKey: permissionGroupsQueryKey,
    queryFn: fetchPermissionGroups,
    enabled,
    staleTime: 30 * 60_000,
  });
}

/** The livery of a unit by its code (and optional type): through its parents once the org units are loaded. */
export function useUnitLivery() {
  const units = useOrgUnits();
  return (code: string | null | undefined, type?: string | null) => liveryOfUnit(code, units.data, type);
}

/** Where the viewer may add members, and with which roles (none: no "Add a member" button). */
export function useMemberAdding() {
  return useQuery({ queryKey: memberAddingQueryKey, queryFn: fetchMemberAdding, staleTime: 5 * 60_000 });
}

/** A member as the Board and the Team Manager edit them (decision D-025). */
export function useMemberManage(id: number) {
  return useQuery({ queryKey: memberManageQueryKey(id), queryFn: () => fetchMemberManage(id), enabled: id > 0 });
}
