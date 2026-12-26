"use client";

import { useQuery, type QueryClient } from "@tanstack/react-query";
import {
  fetchProject,
  fetchProjectCreating,
  fetchProjectMembers,
  fetchProjects,
  fetchSubsystems,
  type ProjectFilters,
} from "./api";

/** Cache keys of the work data. A change invalidates what it may affect (see refreshWork). */
export const workKeys = {
  projects: (filters: Omit<ProjectFilters, "page"> = {}) => ["projects", filters] as const,
  project: (id: number) => ["project", id] as const,
  projectMembers: (id: number) => ["project-members", id] as const,
  projectCreating: ["project-creating"] as const,
  subsystems: (project: number) => ["subsystems", project] as const,
};

export function useProjects(filters: Omit<ProjectFilters, "page"> = {}) {
  return useQuery({ queryKey: workKeys.projects(filters), queryFn: () => fetchProjects(filters) });
}

/** Whether the viewer creates projects (no "New project" button otherwise). */
export function useProjectCreating() {
  return useQuery({ queryKey: workKeys.projectCreating, queryFn: fetchProjectCreating, staleTime: 5 * 60_000 });
}

export function useProject(id: number) {
  return useQuery({ queryKey: workKeys.project(id), queryFn: () => fetchProject(id), enabled: id > 0 });
}

export function useProjectMembers(id: number) {
  return useQuery({
    queryKey: workKeys.projectMembers(id),
    queryFn: () => fetchProjectMembers(id, { is_active: true }),
    enabled: id > 0,
  });
}

export function useSubsystems(project: number | null) {
  return useQuery({
    queryKey: workKeys.subsystems(project ?? 0),
    queryFn: () => fetchSubsystems(project ?? 0),
    enabled: !!project,
  });
}

/**
 * After a change: everything listed again when next shown (projects' counts, the subsystems' progress).
 * The lists are small; being exact matters more.
 */
export function refreshWork(queryClient: QueryClient) {
  return Promise.all(
    ["projects", "project", "project-members", "subsystems"].map((key) =>
      queryClient.invalidateQueries({ queryKey: [key] }),
    ),
  );
}
