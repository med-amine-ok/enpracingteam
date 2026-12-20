import { api } from "@/lib/api/client";
import { dataOf, ensureOk, send } from "@/lib/api/errors";
import { fetchAllPages } from "@/lib/api/pagination";
import type { components } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";

export type Member = components["schemas"]["MemberDetail"];
export type Membership = components["schemas"]["Membership"];
export type MembershipDetail = components["schemas"]["MembershipDetail"];
export type MembershipWrite = components["schemas"]["MembershipWriteRequest"];
export type OrgUnit = components["schemas"]["OrgUnit"];
export type DirectoryOrgFilters = components["schemas"]["DirectoryOrgFilters"];
export type DirectoryPrimaryUnitFilter = components["schemas"]["DirectoryPrimaryUnitFilter"];
export type DirectorySubUnitFilter = components["schemas"]["DirectorySubUnitFilter"];
export type DirectoryRoleTypeFilter = components["schemas"]["DirectoryRoleTypeFilter"];
export type DirectoryLevelFilter = components["schemas"]["DirectoryLevelFilter"];
export type OrgUnitProjectStructure = components["schemas"]["OrgUnitProjectStructure"];
export type OrgStructureProgram = components["schemas"]["OrgStructureProgram"];
export type OrgStructureProject = components["schemas"]["OrgStructureProject"];
export type OrgStructureDepartment = components["schemas"]["OrgStructureDepartment"];
export type OrgStructureSubsystem = components["schemas"]["OrgStructureSubsystem"];
export type OrgStructureChildSubsystem = components["schemas"]["OrgStructureChildSubsystem"];
export type OrgStructurePerson = components["schemas"]["OrgStructurePerson"];
export type OrgUnitWrite = components["schemas"]["OrgUnitRequest"];
export type OrgUnitPatch = components["schemas"]["PatchedOrgUnitRequest"];
export type MemberStatus = components["schemas"]["MemberStatusEnum"];
export type MemberLevel = components["schemas"]["MemberLevelEnum"];
export type UnitType = components["schemas"]["TypeEnum"];
export type Role = components["schemas"]["Role"];
export type RoleScope = components["schemas"]["RoleScopeEnum"];
export type RoleScopeLevel = components["schemas"]["RoleScopeLevelEnum"];
export type RoleType = components["schemas"]["RoleTypeEnum"];
export type RoleWrite = components["schemas"]["OrgRoleWriteRequest"];
export type RolePatch = components["schemas"]["PatchedOrgRoleWriteRequest"];
export type PermissionGroup = components["schemas"]["PermissionGroup"];
export type MemberAdding = components["schemas"]["MemberAdding"];
export type MemberAdd = components["schemas"]["MemberAddRequest"];
export type Position = components["schemas"]["Position"];
export type ProjectChoice = components["schemas"]["ProjectChoice"];
export type MemberManage = components["schemas"]["MemberManage"];
export type MemberManageChange = components["schemas"]["PatchedMemberManageRequest"];
export type MembershipAdd = components["schemas"]["MembershipAddRequest"];

/**
 * Every member with their memberships. The club has under 200 members: loading them once, then
 * searching in the browser, is instant. Phone and Facebook are null unless the viewer may see them.
 */
export function fetchMembers() {
  return fetchAllPages(async (page) =>
    dataOf(await send(() => withSessionRefresh(() => api.GET("/api/members/", { params: { query: { page } } })))),
  );
}

/** Every unit of the organisation (club departments, Formula Student departments, technical teams…). */
export function fetchOrgUnits() {
  return fetchAllPages(async (page) =>
    dataOf(await send(() => withSessionRefresh(() => api.GET("/api/org-units/", { params: { query: { page } } })))),
  );
}

/** Structured directory unit & cascading sub-unit filter options derived dynamically from the org tree. */
export async function fetchDirectoryOrgFilters() {
  return dataOf(await send(() => withSessionRefresh(() => api.GET("/api/org-units/directory-filters/"))));
}

/** Project-centric organizational hierarchy for Project Department and technical teams (programs -> split parts -> PM, Team Board, depts/heads, subsystems -> main/junior). */
export async function fetchOrgUnitProjectStructure(id: number | string) {
  return dataOf(
    await send(() =>
      withSessionRefresh(() => api.GET("/api/org-units/{id}/structure/", { params: { path: { id: String(id) } } })),
    ),
  );
}

/** Create a new organizational unit (Club System Admin, or owning Technical-Team Admin for child technical depts). */
export async function createOrgUnit(body: OrgUnitWrite) {
  return dataOf(await send(() => withSessionRefresh(() => api.POST("/api/org-units/", { body }))));
}

/** Update an organizational unit (name, short_name, description, parent, head_member_id, is_active…). */
export async function updateOrgUnit(id: number | string, body: OrgUnitPatch) {
  return dataOf(
    await send(() =>
      withSessionRefresh(() => api.PATCH("/api/org-units/{id}/", { params: { path: { id: String(id) } }, body })),
    ),
  );
}

/** List all visible roles (masks confidential ranking roles for non-admin/non-ranking callers). */
export async function fetchRoles(query?: { scope?: string; search?: string }) {
  return dataOf(await send(() => withSessionRefresh(() => api.GET("/api/roles/", { params: { query } }))));
}

/** Create a catalog or project-specific role bound to one of the 7 predefined permission groups. */
export async function createRole(body: RoleWrite) {
  return dataOf(await send(() => withSessionRefresh(() => api.POST("/api/roles/", { body }))));
}

/** Update an existing role. */
export async function updateRole(id: number, body: RolePatch) {
  return dataOf(
    await send(() => withSessionRefresh(() => api.PATCH("/api/roles/{id}/", { params: { path: { id } }, body }))),
  );
}

/** Safe-delete a custom unreferenced role. */
export async function deleteRole(id: number) {
  ensureOk(await send(() => withSessionRefresh(() => api.DELETE("/api/roles/{id}/", { params: { path: { id } } }))));
}

/** Read-only catalog of the 7 predefined RBAC permission groups (Club System Admin only). */
export async function fetchPermissionGroups() {
  return dataOf(await send(() => withSessionRefresh(() => api.GET("/api/permission-groups/"))));
}

/** Create a global membership (preserves existing primary unless replace_primary=true). */
export async function createMembership(body: MembershipWrite) {
  return dataOf(await send(() => withSessionRefresh(() => api.POST("/api/memberships/", { body }))));
}

/** Soft-end a membership (preserves history). */
export async function softEndMembership(id: number) {
  ensureOk(
    await send(() => withSessionRefresh(() => api.DELETE("/api/memberships/{id}/", { params: { path: { id } } }))),
  );
}

/** Where the viewer may add members from the web app, and with which roles (decision D-024). */
export async function fetchMemberAdding() {
  return dataOf(await send(() => withSessionRefresh(() => api.GET("/api/members/add/"))));
}

/** Adds a member with their first membership; they are e-mailed how to sign in. */
export async function addMember(body: MemberAdd) {
  return dataOf(await send(() => withSessionRefresh(() => api.POST("/api/members/add/", { body }))));
}

/** A member as the Board and the Team Manager edit them (decision D-025). */
export async function fetchMemberManage(id: number) {
  return dataOf(
    await send(() => withSessionRefresh(() => api.GET("/api/members/{id}/manage/", { params: { path: { id } } }))),
  );
}

/** Changes who a member is, their status and their projects (the others end today). */
export async function changeMember(id: number, body: MemberManageChange) {
  return dataOf(
    await send(() =>
      withSessionRefresh(() => api.PATCH("/api/members/{id}/manage/", { params: { path: { id } }, body })),
    ),
  );
}

/** Gives a member a unit and a role, or a position in the club. */
export async function addMembership(id: number, body: MembershipAdd) {
  return dataOf(
    await send(() =>
      withSessionRefresh(() => api.POST("/api/members/{id}/manage/memberships/", { params: { path: { id } }, body })),
    ),
  );
}

/** Ends one of a member's memberships today. */
export async function endMembership(id: number, membership: number) {
  return dataOf(
    await send(() =>
      withSessionRefresh(() =>
        api.POST("/api/members/{id}/manage/memberships/{membership_pk}/end/", {
          params: { path: { id, membership_pk: membership } },
        }),
      ),
    ),
  );
}

/** Primary role scope of a unit (apps/members/access.py scope_of). */
export function scopeOfUnit(type: UnitType): Role["scope"] {
  if (type === "fs_team" || type === "fs_department") {
    return "fs_team";
  }
  if (type === "technical_team" || type === "technical_department") {
    return "technical_project";
  }
  return "club";
}

/** All role scopes accepted for a unit (technical teams/depts accept technical_project and club roles). */
export function allowedScopesOfUnit(type: UnitType): Role["scope"][] {
  if (type === "fs_team" || type === "fs_department") {
    return ["fs_team"];
  }
  if (type === "technical_team" || type === "technical_department") {
    return ["technical_project", "club"];
  }
  return ["club"];
}

/** Delete a member (club admins): for good if nothing names them, else their account is closed (`deleted: false`). */
export async function deleteMember(id: number) {
  return dataOf(
    await send(() => withSessionRefresh(() => api.DELETE("/api/members/{id}/manage/", { params: { path: { id } } }))),
  );
}
