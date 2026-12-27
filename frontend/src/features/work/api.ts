import { api } from "@/lib/api/client";
import { dataOf, ensureOk, send } from "@/lib/api/errors";
import { fetchAllPages } from "@/lib/api/pagination";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";

type Schemas = components["schemas"];

export type Project = Schemas["Project"];
export type ProjectDetail = Schemas["ProjectDetail"];
export type ProjectStatus = Schemas["ProjectStatusEnum"];
export type ProjectHealth = Schemas["ProjectHealthEnum"];
export type ProjectType = Schemas["ProjectTypeEnum"];
export type ProjectHierarchyRole = Schemas["ProjectHierarchyRoleEnum"];
export type ProjectMemberScope = Schemas["ScopeTypeEnum"];
export type ProjectTeamMember = Schemas["ProjectTeamMember"];
export type ProjectMemberWrite = Schemas["ProjectMemberWriteRequest"];
export type ProjectMemberUpdate = Schemas["PatchedProjectMemberUpdateRequest"];
export type ProjectRelationSummary = Schemas["ProjectRelationSummary"];
export type Subsystem = Schemas["Subsystem"];
export type SubsystemStatus = Schemas["SubsystemStatusEnum"];
export type StepState = Schemas["StepState"];
export type LifecycleStep = Schemas["LifecycleStep"];
export type ProjectFilters = NonNullable<operations["projects_list"]["parameters"]["query"]>;

/** Club for projects created under club departments/poles; Technical for all other org units. */
export function inferProjectType(unitType: string | undefined): ProjectType {
  return unitType === "club_department" || unitType === "club_pole" ? "club" : "technical";
}

export const PROJECT_STATUSES: ProjectStatus[] = ["planned", "active", "on_hold", "completed"];
export const PROJECT_HEALTHS: ProjectHealth[] = ["on_track", "at_risk", "planning", "on_hold", "completed"];
export const PROJECT_TYPES: ProjectType[] = ["club", "technical"];
export const PROJECT_HIERARCHY_ROLES: ProjectHierarchyRole[] = ["program", "part"];
export const PROJECT_MEMBER_SCOPES: ProjectMemberScope[] = ["project", "department", "subsystem"];
export const SUBSYSTEM_STATUSES: SubsystemStatus[] = ["planned", "active", "blocked", "complete"];

/** An API call with the session renewed if needed, a network failure becoming ApiError(0). */
function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

// --- Projects ---

export function fetchProjects(query: Omit<ProjectFilters, "page"> = {}) {
  return fetchAllPages(async (page) =>
    dataOf(await call(() => api.GET("/api/projects/", { params: { query: { ...query, page } } }))),
  );
}

export async function fetchProject(id: number) {
  return dataOf(await call(() => api.GET("/api/projects/{id}/", { params: { path: { id } } })));
}

export async function updateProject(id: number, body: Schemas["PatchedProjectRequest"]) {
  return dataOf(await call(() => api.PATCH("/api/projects/{id}/", { params: { path: { id } }, body })));
}

export async function deleteProject(id: number) {
  ensureOk(await call(() => api.DELETE("/api/projects/{id}/", { params: { path: { id } } })));
}

export async function fetchProjectMembers(
  projectId: number,
  query: NonNullable<operations["projects_members_list"]["parameters"]["query"]> = {},
) {
  return dataOf(
    await call(() => api.GET("/api/projects/{id}/members/", { params: { path: { id: projectId }, query } })),
  );
}

export async function addProjectMember(projectId: number, body: ProjectMemberWrite) {
  return dataOf(
    await call(() => api.POST("/api/projects/{id}/members/", { params: { path: { id: projectId } }, body })),
  );
}

export async function updateProjectMember(projectId: number, pmId: number, body: ProjectMemberUpdate) {
  return dataOf(
    await call(() =>
      api.PATCH("/api/projects/{id}/members/{pm_id}/", { params: { path: { id: projectId, pm_id: pmId } }, body }),
    ),
  );
}

export async function removeProjectMember(projectId: number, pmId: number) {
  ensureOk(
    await call(() =>
      api.DELETE("/api/projects/{id}/members/{pm_id}/", { params: { path: { id: projectId, pm_id: pmId } } }),
    ),
  );
}

export type ProjectCreate = Schemas["ProjectRequest"];

/** Whether the viewer creates projects: the Board and the Team Manager (decision D-025). */
export async function fetchProjectCreating() {
  return dataOf(await call(() => api.GET("/api/projects/creating/")));
}

/** Creates a project, with its manager (charter art. 2 and 6: named by the Board). */
export async function createProject(body: ProjectCreate) {
  return dataOf(await call(() => api.POST("/api/projects/", { body })));
}

// --- Subsystems and lifecycle ---

export function fetchSubsystems(project: number) {
  return fetchAllPages(async (page) =>
    dataOf(await call(() => api.GET("/api/subsystems/", { params: { query: { project, page } } }))),
  );
}

export async function updateSubsystemStatus(id: number, status: SubsystemStatus) {
  return dataOf(await call(() => api.PATCH("/api/subsystems/{id}/", { params: { path: { id } }, body: { status } })));
}

export async function tickStep(subsystem: number, step: number, isComplete: boolean) {
  return dataOf(
    await call(() =>
      api.PATCH("/api/subsystems/{id}/steps/{step_id}/", {
        params: { path: { id: subsystem, step_id: step } },
        body: { is_complete: isComplete },
      }),
    ),
  );
}
