import { api } from "@/lib/api/client";
import { dataOf, ensureOk, send } from "@/lib/api/errors";
import { fetchAllPages } from "@/lib/api/pagination";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";

type Schemas = components["schemas"];

export type Subsystem = Schemas["Subsystem"];
export type SubsystemDetail = Schemas["SubsystemDetail"];
export type SubsystemStatus = Schemas["SubsystemStatusEnum"];
export type SubsystemTreeNode = Omit<Schemas["SubsystemTreeNode"], "children"> & {
  children: SubsystemTreeNode[];
};
export type SubsystemStepProgressItem = Schemas["SubsystemStepProgressItem"];
export type SubsystemStepsConfigResponse = Schemas["SubsystemStepsConfigResponse"];
export type SubsystemStatusHistory = Schemas["SubsystemStatusHistory"];
export type MemberSubsystem = Schemas["MemberSubsystem"];
export type MemberSummary = Schemas["MemberSummary"];
export type MemberSubsystemHistoryResponse = Schemas["MemberSubsystemHistoryResponse"];
export type SubsystemCreate = Schemas["SubsystemCreateRequest"];
export type SubsystemUpdate = Schemas["PatchedSubsystemUpdateRequest"];
export type SubsystemCloneBlueprint = Schemas["SubsystemCloneBlueprintRequest"];
export type SubsystemFilters = NonNullable<operations["subsystems_list"]["parameters"]["query"]>;
export type MemberLevel = Schemas["MemberLevelEnum"];

export const SUBSYSTEM_STATUSES: SubsystemStatus[] = ["planned", "active", "blocked", "complete"];
export const MEMBER_LEVELS: MemberLevel[] = ["main", "junior"];

function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

export function fetchSubsystemsList(query: Omit<SubsystemFilters, "page"> = {}) {
  return fetchAllPages(async (page) =>
    dataOf(await call(() => api.GET("/api/subsystems/", { params: { query: { ...query, page } } }))),
  );
}

export async function fetchSubsystemTree(query: { project?: number; org_unit?: number } = {}) {
  const data = dataOf(await call(() => api.GET("/api/subsystems/tree/", { params: { query } })));
  return data as unknown as SubsystemTreeNode[];
}

export async function fetchMySubsystems(includeComplete = false) {
  return dataOf(
    await call(() =>
      api.GET("/api/subsystems/my-subsystems/", {
        params: { query: includeComplete ? { include_complete: true } : {} },
      }),
    ),
  );
}

export async function fetchSubsystemDetail(id: number) {
  return dataOf(await call(() => api.GET("/api/subsystems/{id}/", { params: { path: { id } } })));
}

export async function createSubsystem(body: SubsystemCreate) {
  return dataOf(await call(() => api.POST("/api/subsystems/", { body })));
}

export async function updateSubsystem(id: number, body: SubsystemUpdate) {
  return dataOf(await call(() => api.PATCH("/api/subsystems/{id}/", { params: { path: { id } }, body })));
}

export async function deleteSubsystem(id: number) {
  ensureOk(await call(() => api.DELETE("/api/subsystems/{id}/", { params: { path: { id } } })));
}

export async function changeSubsystemStatus(id: number, status: SubsystemStatus, reason = "") {
  return dataOf(
    await call(() =>
      api.POST("/api/subsystems/{id}/status/", {
        params: { path: { id } },
        body: { status, reason },
      }),
    ),
  );
}

export async function fetchSubsystemStatusHistory(id: number) {
  return dataOf(await call(() => api.GET("/api/subsystems/{id}/status-history/", { params: { path: { id } } })));
}

export async function fetchSubsystemStepsConfig(id: number) {
  return dataOf(await call(() => api.GET("/api/subsystems/{id}/steps/", { params: { path: { id } } })));
}

export async function setSubsystemSteps(id: number, body: Schemas["SubsystemLifecycleStepsSetRequest"]) {
  return dataOf(await call(() => api.PUT("/api/subsystems/{id}/steps/", { params: { path: { id } }, body })));
}

export async function createSubsystemCustomStep(
  id: number,
  body: Schemas["SubsystemCustomLifecycleStepCreateRequest"],
) {
  return dataOf(await call(() => api.POST("/api/subsystems/{id}/steps/custom/", { params: { path: { id } }, body })));
}

export async function toggleSubsystemStep(
  id: number,
  stepId: number,
  body: Schemas["SubsystemStepToggleRequest"] = {},
) {
  return dataOf(
    await call(() =>
      api.POST("/api/subsystems/{id}/steps/{step_id}/toggle/", {
        params: { path: { id, step_id: stepId } },
        body,
      }),
    ),
  );
}

export async function fetchSubsystemMembers(id: number, includeInactive = false) {
  return dataOf(
    await call(() =>
      api.GET("/api/subsystems/{id}/members/", {
        params: { path: { id }, query: includeInactive ? { include_inactive: true } : {} },
      }),
    ),
  );
}

export async function assignSubsystemMember(id: number, body: Schemas["MemberSubsystemAssignRequest"]) {
  return dataOf(await call(() => api.POST("/api/subsystems/{id}/members/", { params: { path: { id } }, body })));
}

export async function updateSubsystemAssignment(
  assignmentId: number,
  body: Schemas["PatchedMemberSubsystemUpdateRequest"],
) {
  return dataOf(
    await call(() => api.PATCH("/api/subsystems/assignments/{id}/", { params: { path: { id: assignmentId } }, body })),
  );
}

export async function unassignSubsystemMember(assignmentId: number) {
  ensureOk(
    await call(() =>
      api.DELETE("/api/subsystems/assignments/{id}/", {
        params: { path: { id: assignmentId } },
      }),
    ),
  );
}

export async function transitionSubsystemAssignment(
  assignmentId: number,
  body: Schemas["MemberSubsystemTransitionRequest"],
) {
  return dataOf(
    await call(() =>
      api.POST("/api/subsystems/assignments/{id}/transition/", {
        params: { path: { id: assignmentId } },
        body,
      }),
    ),
  );
}

export async function fetchMemberSubsystemHistory(memberId: number) {
  return dataOf(
    await call(() =>
      api.GET("/api/subsystems/members/{member_id}/history/", { params: { path: { member_id: memberId } } }),
    ),
  );
}

export async function cloneSubsystemBlueprint(body: SubsystemCloneBlueprint) {
  return dataOf(await call(() => api.POST("/api/subsystems/clone-blueprint/", { body })));
}
