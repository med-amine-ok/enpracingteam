import type { Member } from "@/features/members/api";
import { currentMemberships } from "@/features/members/memberships";
import { clubToday } from "@/lib/dates";
import type { WizardBootstrap, WizardDraft } from "../wizard-api";
import { nextTempId } from "./wizard-types";
import type {
  BasicsState,
  ChildDepartmentsState,
  FlatOrgNode,
  MemberRef,
  MembersAssignmentsState,
  NewRoleSpec,
  OrgMembershipAssign,
  OrgRef,
  OrgStructureState,
  ProjectMemberAssign,
  RoleRef,
  RolesState,
  SelectedExistingSubsystem,
  SelectedRoleSpec,
  StagedLifecycleSpec,
  SubsystemAssign,
  SubsystemsState,
  WizardState,
  WizardStepKey,
} from "./wizard-types";

export const PROGRAM_TEAM_BOARD_TEMP_ID = "tmp-org-team-board";
export const PROGRAM_TEAM_LEAD_ROLE_TEMP_ID = "tmp-role-team-lead";
export const PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID = "tmp-role-team-manager";

export const GROUP_NAME_TO_ROLE_TYPE: Record<string, "admin" | "head_of_department" | "member"> = {
  Admins: "admin",
  "Department Heads": "head_of_department",
  "Project Managers": "head_of_department",
  Members: "member",
};

export function isTeamBoardDepartmentSpec(d: { temp_id?: string; is_team_board?: boolean }): boolean {
  return Boolean(d.is_team_board || d.temp_id === PROGRAM_TEAM_BOARD_TEMP_ID);
}

export function isTeamBoardLeadRoleSpec(r: { temp_id?: string; is_team_board_lead?: boolean }): boolean {
  return Boolean(r.is_team_board_lead || r.temp_id === PROGRAM_TEAM_LEAD_ROLE_TEMP_ID);
}

export function isTeamBoardManagerRoleSpec(r: { temp_id?: string; is_team_board_manager?: boolean }): boolean {
  return Boolean(r.is_team_board_manager || r.temp_id === PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID);
}

/**
 * Dynamically enforce mandatory Team Board department & predefined Team Lead / optional Team Manager
 * roles on Technical Programs using backend-provided `bootstrap.program_team_board_defaults`.
 */
export function ensureProgramTeamBoardState(
  state: WizardState,
  bootstrap: WizardBootstrap,
  isTech: boolean,
  seedOptionalTeamManager = false,
): WizardState {
  if (!isTech) {
    return state;
  }
  const isProgram = state.basics.hierarchy_role === "program";
  if (!isProgram) {
    const nextNewDepts = state.child_departments.new_departments.filter((d) => !isTeamBoardDepartmentSpec(d));
    const nextNewRoles = state.roles.new_roles.filter(
      (r) => !isTeamBoardLeadRoleSpec(r) && !isTeamBoardManagerRoleSpec(r),
    );
    if (
      nextNewDepts.length === state.child_departments.new_departments.length &&
      nextNewRoles.length === state.roles.new_roles.length
    ) {
      return state;
    }
    return {
      ...state,
      child_departments: { ...state.child_departments, new_departments: nextNewDepts },
      roles: { ...state.roles, new_roles: nextNewRoles },
    };
  }

  const defaults = bootstrap.program_team_board_defaults;
  const deptName = defaults?.department.name || "Team Board";
  const deptShort = defaults?.department.short_name || "TB";
  const adminsGroup = bootstrap.permission_groups.find((g) => g.name === "Admins") ?? bootstrap.permission_groups[0];
  const leadCfg = defaults?.team_lead_role;
  const mgrCfg = defaults?.team_manager_role;

  let nextNewDepts = [...state.child_departments.new_departments];
  let boardSpec = nextNewDepts.find((d) => isTeamBoardDepartmentSpec(d));
  if (!boardSpec) {
    boardSpec = {
      temp_id: PROGRAM_TEAM_BOARD_TEMP_ID,
      name: deptName,
      short_name: deptShort,
      is_team_board: true,
    };
    nextNewDepts = [boardSpec, ...nextNewDepts];
  } else if (!boardSpec.is_team_board) {
    nextNewDepts = nextNewDepts.map((d) => (d.temp_id === boardSpec!.temp_id ? { ...d, is_team_board: true } : d));
  }
  const boardRef = boardSpec.temp_id;

  let nextNewRoles = [...state.roles.new_roles];
  const rolesWereEmpty = nextNewRoles.length === 0 && state.roles.selected_roles.length === 0;
  const hasLead = nextNewRoles.some((r) => isTeamBoardLeadRoleSpec(r));
  if (!hasLead) {
    nextNewRoles = [
      {
        temp_id: PROGRAM_TEAM_LEAD_ROLE_TEMP_ID,
        name: leadCfg?.name || "Team Lead",
        role_type: "admin",
        permission_group_id: leadCfg?.permission_group_id ?? adminsGroup?.id ?? 0,
        org_unit_ref: boardRef,
        subsystem_ref: null,
        can_be_project_manager: true,
        is_leadership: true,
        is_project_specific: true,
        is_team_board_lead: true,
      },
      ...nextNewRoles,
    ];
  } else {
    nextNewRoles = nextNewRoles.map((r) =>
      isTeamBoardLeadRoleSpec(r)
        ? {
            ...r,
            org_unit_ref: boardRef,
            subsystem_ref: null,
            role_type: "admin",
            can_be_project_manager: true,
            is_leadership: true,
            is_team_board_lead: true,
          }
        : r,
    );
  }

  if (seedOptionalTeamManager || rolesWereEmpty) {
    const hasMgr = nextNewRoles.some((r) => isTeamBoardManagerRoleSpec(r));
    if (!hasMgr) {
      const mgrRole: NewRoleSpec = {
        temp_id: PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID,
        name: mgrCfg?.name || "Team Manager",
        role_type: "admin",
        permission_group_id: mgrCfg?.permission_group_id ?? adminsGroup?.id ?? 0,
        org_unit_ref: boardRef,
        subsystem_ref: null,
        can_be_project_manager: false,
        is_leadership: true,
        is_project_specific: true,
        is_team_board_manager: true,
      };
      nextNewRoles = [nextNewRoles[0], mgrRole, ...nextNewRoles.slice(1)];
    }
  }

  return {
    ...state,
    child_departments: {
      ...state.child_departments,
      existing_org_unit_ids: state.org_structure.mode === "new" ? [] : state.child_departments.existing_org_unit_ids,
      new_departments: nextNewDepts,
    },
    roles: {
      selected_roles: state.org_structure.mode === "new" ? [] : state.roles.selected_roles,
      new_roles: nextNewRoles,
    },
  };
}

export function asWizardStepKey(key: string): WizardStepKey {
  if (key === "roster" || key === "assignments") {
    return "members_assignments";
  }
  const valid: readonly WizardStepKey[] = [
    "basics",
    "org_structure",
    "child_departments",
    "subsystems",
    "roles",
    "members_assignments",
    "review",
  ];
  return (valid.includes(key as WizardStepKey) ? key : "basics") as WizardStepKey;
}

export function flattenOrgTree(nodes: Array<Record<string, unknown>>): FlatOrgNode[] {
  const out: FlatOrgNode[] = [];
  function walk(list: Array<Record<string, unknown>>) {
    for (const node of list) {
      const hm = node.head_member as { id: number; first_name: string; last_name: string } | null | undefined;
      out.push({
        id: Number(node.id),
        code: (node.code as string | null) ?? null,
        name: String(node.name ?? ""),
        short_name: String(node.short_name ?? ""),
        type: String(node.type ?? ""),
        parent: node.parent == null ? null : Number(node.parent),
        head_member: hm
          ? { id: Number(hm.id), first_name: String(hm.first_name), last_name: String(hm.last_name) }
          : null,
        member_count: Number(node.member_count ?? 0),
        is_team_board: Boolean(node.is_team_board),
      });
      const children = node.children as Array<Record<string, unknown>> | undefined;
      if (Array.isArray(children) && children.length > 0) {
        walk(children);
      }
    }
  }
  walk(nodes);
  return out;
}

export function defaultLifecycleSpec(bootstrap: WizardBootstrap): StagedLifecycleSpec {
  return {
    mode: "default",
    selected_steps: bootstrap.lifecycle_steps.map((s, idx) => ({
      lifecycle_step_id: s.id,
      step_order: idx + 1,
      is_validation_step_override: null,
    })),
    custom_steps: [],
  };
}

function hydrateLifecycleSpec(raw: unknown, bootstrap: WizardBootstrap): StagedLifecycleSpec {
  if (!raw || typeof raw !== "object") {
    return defaultLifecycleSpec(bootstrap);
  }
  const obj = raw as Record<string, unknown>;
  const mode = obj.mode === "custom" ? "custom" : "default";
  const selected_steps = Array.isArray(obj.selected_steps)
    ? (obj.selected_steps as StagedLifecycleSpec["selected_steps"])
    : Array.isArray(obj.steps)
      ? (obj.steps as StagedLifecycleSpec["selected_steps"])
      : defaultLifecycleSpec(bootstrap).selected_steps;
  const custom_steps = Array.isArray(obj.custom_steps) ? (obj.custom_steps as StagedLifecycleSpec["custom_steps"]) : [];
  return { mode, selected_steps, custom_steps };
}

/** Hydrate complete local React state directly from `draft.payload` (single source of truth). */
export function hydrateWizardState(draft: WizardDraft, bootstrap: WizardBootstrap): WizardState {
  const isTech = draft.workflow_type === "technical";
  const payload = (draft.payload ?? {}) as Record<string, Record<string, unknown> | undefined>;
  const rawBasics = payload.basics ?? {};
  const rawOrg = payload.org_structure ?? {};
  const rawDepts = payload.child_departments ?? {};
  const rawSubs = payload.subsystems ?? {};
  const rawRoles = payload.roles ?? {};
  const rawUnified = payload.members_assignments;
  const rawRoster = payload.roster ?? {};
  const rawAssign = payload.assignments ?? {};
  const rawMa = rawUnified && Object.keys(rawUnified).length > 0 ? rawUnified : { ...rawRoster, ...rawAssign };

  const basics: BasicsState = {
    name: String(rawBasics.name ?? ""),
    code: String(rawBasics.code ?? ""),
    key: String(rawBasics.key ?? ""),
    project_type: isTech ? "technical" : "club",
    hierarchy_role: isTech
      ? rawBasics.hierarchy_role === "part" ||
        rawBasics.parent_project_id != null ||
        (!rawBasics.hierarchy_role && !bootstrap.rights.can_create_programs)
        ? "part"
        : "program"
      : null,
    parent_project_id: isTech && rawBasics.parent_project_id != null ? Number(rawBasics.parent_project_id) : null,
    related_technical_project_id:
      !isTech && rawBasics.related_technical_project_id != null ? Number(rawBasics.related_technical_project_id) : null,
    season_id: rawBasics.season_id != null ? Number(rawBasics.season_id) : (bootstrap.seasons[0]?.id ?? null),
    start_date: String(rawBasics.start_date ?? ""),
    end_date: String(rawBasics.end_date ?? ""),
    description: String(rawBasics.description ?? ""),
  };

  const rawNewOrg = (rawOrg.new_org_unit as Record<string, unknown> | null | undefined) ?? {};
  const isTechProgram = isTech && basics.hierarchy_role === "program";
  const orgMode: "existing" | "new" =
    isTech && basics.hierarchy_role === "part"
      ? "existing"
      : isTechProgram
        ? "new"
        : rawOrg.mode === "new" && bootstrap.rights.can_create_units
          ? "new"
          : "existing";

  const org_structure: OrgStructureState = {
    mode: orgMode,
    existing_org_unit_id:
      orgMode === "existing" && rawOrg.existing_org_unit_id != null ? Number(rawOrg.existing_org_unit_id) : null,
    new_org_unit: {
      temp_id: String(rawNewOrg.temp_id || "tmp-org-1"),
      name: String(rawNewOrg.name ?? ""),
      short_name: String(rawNewOrg.short_name ?? ""),
      description: String(rawNewOrg.description ?? ""),
      type: String(rawNewOrg.type || (isTech ? "technical_team" : "club_pole")),
      parent_id: rawNewOrg.parent_id != null ? Number(rawNewOrg.parent_id) : bootstrap.defaults.project_department_id,
    },
    participating_org_unit_ids: Array.isArray(rawOrg.participating_org_unit_ids)
      ? (rawOrg.participating_org_unit_ids as unknown[]).map(Number).filter((n) => Number.isFinite(n))
      : [],
  };

  const child_departments: ChildDepartmentsState = {
    existing_org_unit_ids:
      orgMode === "new"
        ? []
        : Array.isArray(rawDepts.existing_org_unit_ids)
          ? (rawDepts.existing_org_unit_ids as unknown[]).map(Number).filter((n) => Number.isFinite(n))
          : [],
    new_departments: Array.isArray(rawDepts.new_departments)
      ? (rawDepts.new_departments as ChildDepartmentsState["new_departments"])
      : [],
  };

  const selected_existing_subsystems: SelectedExistingSubsystem[] = Array.isArray(rawSubs.selected_existing_subsystems)
    ? (rawSubs.selected_existing_subsystems as SelectedExistingSubsystem[])
    : [];

  const new_subsystems = Array.isArray(rawSubs.new_subsystems)
    ? (rawSubs.new_subsystems as Array<Record<string, unknown>>).map((s) => ({
        temp_id: String(s.temp_id ?? ""),
        name: String(s.name ?? ""),
        description: String(s.description ?? ""),
        org_unit_ref: (s.org_unit_ref as OrgRef) ?? "",
        parent_subsystem_ref: s.parent_subsystem_ref ? String(s.parent_subsystem_ref) : null,
        lifecycle_steps: hydrateLifecycleSpec(s.lifecycle_steps, bootstrap),
      }))
    : [];

  const subsystems: SubsystemsState = {
    selected_existing_subsystems,
    new_subsystems,
  };

  const selected_roles: SelectedRoleSpec[] = Array.isArray(rawRoles.selected_roles)
    ? (rawRoles.selected_roles as SelectedRoleSpec[])
    : Array.isArray(rawRoles.selected_role_ids)
      ? (rawRoles.selected_role_ids as unknown[])
          .map(Number)
          .filter((n) => Number.isFinite(n))
          .map((role_id) => ({ role_id, org_unit_ref: null, subsystem_ref: null }))
      : [];

  const new_roles: NewRoleSpec[] = Array.isArray(rawRoles.new_roles)
    ? (rawRoles.new_roles as Array<Record<string, unknown>>).map((r) => {
        const pgId = Number(r.permission_group_id ?? 0);
        const pg = bootstrap.permission_groups.find((g) => g.id === pgId);
        const derivedType = (pg && GROUP_NAME_TO_ROLE_TYPE[pg.name]) || "member";
        const roleType =
          r.role_type === "admin" || r.role_type === "head_of_department" || r.role_type === "member"
            ? r.role_type
            : derivedType;
        return {
          temp_id: String(r.temp_id ?? ""),
          name: String(r.name ?? ""),
          role_type: roleType,
          permission_group_id: pgId,
          org_unit_ref: (r.org_unit_ref as OrgRef | null) ?? null,
          subsystem_ref: r.subsystem_ref ? String(r.subsystem_ref) : null,
          can_be_project_manager: Boolean(r.can_be_project_manager),
          is_leadership:
            typeof r.is_leadership === "boolean"
              ? r.is_leadership
              : roleType === "admin" || roleType === "head_of_department",
          is_project_specific: r.is_project_specific !== false,
          ...(r.is_team_board_lead || String(r.temp_id ?? "") === PROGRAM_TEAM_LEAD_ROLE_TEMP_ID
            ? { is_team_board_lead: true }
            : {}),
          ...(r.is_team_board_manager || String(r.temp_id ?? "") === PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID
            ? { is_team_board_manager: true }
            : {}),
        };
      })
    : [];

  const roles: RolesState = { selected_roles, new_roles };

  const members_assignments: MembersAssignmentsState = {
    existing_member_ids: Array.isArray(rawMa.existing_member_ids)
      ? (rawMa.existing_member_ids as unknown[]).map(Number).filter((n) => Number.isFinite(n))
      : [],
    new_members: Array.isArray(rawMa.new_members) ? (rawMa.new_members as MembersAssignmentsState["new_members"]) : [],
    project_manager_ref:
      rawMa.project_manager_ref != null && rawMa.project_manager_ref !== ""
        ? typeof rawMa.project_manager_ref === "number" || /^\d+$/.test(String(rawMa.project_manager_ref))
          ? Number(rawMa.project_manager_ref)
          : String(rawMa.project_manager_ref)
        : null,
    project_manager_role_ref:
      rawMa.project_manager_role_ref != null && rawMa.project_manager_role_ref !== ""
        ? typeof rawMa.project_manager_role_ref === "number" || /^\d+$/.test(String(rawMa.project_manager_role_ref))
          ? Number(rawMa.project_manager_role_ref)
          : String(rawMa.project_manager_role_ref)
        : null,
    org_memberships: Array.isArray(rawMa.org_memberships) ? (rawMa.org_memberships as OrgMembershipAssign[]) : [],
    project_members: Array.isArray(rawMa.project_members) ? (rawMa.project_members as ProjectMemberAssign[]) : [],
    subsystem_assignments: Array.isArray(rawMa.subsystem_assignments)
      ? (rawMa.subsystem_assignments as SubsystemAssign[])
      : [],
  };

  const hydrated: WizardState = {
    basics,
    org_structure,
    child_departments,
    subsystems,
    roles,
    members_assignments,
  };
  return ensureProgramTeamBoardState(hydrated, bootstrap, isTech, false);
}

/** Serialize one wizard step into the exact backend payload shape. */
export function serializeStepPayload(
  stepKey: WizardStepKey,
  state: WizardState,
  isTech: boolean,
): Record<string, unknown> {
  switch (stepKey) {
    case "basics":
      return {
        name: state.basics.name.trim(),
        code: state.basics.code.trim(),
        key: state.basics.key.trim().toUpperCase(),
        project_type: isTech ? "technical" : "club",
        hierarchy_role: isTech ? (state.basics.hierarchy_role ?? "program") : null,
        parent_project_id: isTech && state.basics.hierarchy_role === "part" ? state.basics.parent_project_id : null,
        related_technical_project_id: !isTech ? state.basics.related_technical_project_id : null,
        // A Part always takes the season of its Program: the server fills it in.
        season_id: isTech && state.basics.hierarchy_role === "part" ? null : state.basics.season_id,
        start_date: state.basics.start_date || null,
        end_date: state.basics.end_date || null,
        description: state.basics.description.trim(),
      };
    case "org_structure": {
      const effectiveMode = isTech && state.basics.hierarchy_role === "program" ? "new" : state.org_structure.mode;
      return effectiveMode === "new"
        ? {
            mode: "new",
            existing_org_unit_id: null,
            new_org_unit: {
              ...state.org_structure.new_org_unit,
              name: state.org_structure.new_org_unit.name.trim(),
              short_name: state.org_structure.new_org_unit.short_name.trim(),
              description: state.org_structure.new_org_unit.description.trim(),
            },
            participating_org_unit_ids: isTech ? [] : state.org_structure.participating_org_unit_ids,
          }
        : {
            mode: "existing",
            existing_org_unit_id: state.org_structure.existing_org_unit_id,
            new_org_unit: null,
            participating_org_unit_ids: isTech ? [] : state.org_structure.participating_org_unit_ids,
          };
    }
    case "child_departments":
      return {
        existing_org_unit_ids: state.org_structure.mode === "new" ? [] : state.child_departments.existing_org_unit_ids,
        new_departments: state.child_departments.new_departments,
      };
    case "subsystems":
      return {
        selected_existing_subsystems: state.subsystems.selected_existing_subsystems,
        new_subsystems: state.subsystems.new_subsystems.map((s) => ({
          temp_id: s.temp_id,
          name: s.name.trim(),
          description: (s.description ?? "").trim(),
          org_unit_ref: s.org_unit_ref,
          ...(s.parent_subsystem_ref ? { parent_subsystem_ref: s.parent_subsystem_ref } : {}),
          lifecycle_steps:
            s.lifecycle_steps.mode === "default"
              ? { mode: "default" }
              : {
                  mode: "custom",
                  custom_steps: s.lifecycle_steps.custom_steps,
                  selected_steps: s.lifecycle_steps.selected_steps,
                },
        })),
      };
    case "roles":
      return {
        selected_roles: isTech ? [] : state.roles.selected_roles,
        new_roles: state.roles.new_roles,
      };
    case "members_assignments":
      return {
        existing_member_ids: state.members_assignments.existing_member_ids,
        new_members: state.members_assignments.new_members,
        project_manager_ref: state.members_assignments.project_manager_ref,
        project_manager_role_ref: state.members_assignments.project_manager_role_ref,
        org_memberships: state.members_assignments.org_memberships,
        project_members: state.members_assignments.project_members,
        subsystem_assignments: state.members_assignments.subsystem_assignments,
      };
    default:
      return {};
  }
}

export type ParticipatingDeptOption = {
  ref: OrgRef;
  name: string;
  is_new: boolean;
  type: string;
  is_team_board?: boolean;
};

/** Resolve all active participating departments for the current wizard state. */
export function getParticipatingDepartments(
  state: WizardState,
  flatUnits: FlatOrgNode[],
  isTech: boolean,
): ParticipatingDeptOption[] {
  const byId = new Map(flatUnits.map((u) => [u.id, u]));
  if (isTech) {
    const out: ParticipatingDeptOption[] = [];
    for (const id of state.child_departments.existing_org_unit_ids) {
      const u = byId.get(id);
      if (u) out.push({ ref: id, name: u.name, is_new: false, type: u.type, is_team_board: u.is_team_board });
    }
    for (const d of state.child_departments.new_departments) {
      out.push({
        ref: d.temp_id,
        name: d.name,
        is_new: true,
        type: "technical_department",
        is_team_board: isTeamBoardDepartmentSpec(d),
      });
    }
    return out;
  }
  const out: ParticipatingDeptOption[] = [];
  if (state.org_structure.mode === "existing" && state.org_structure.existing_org_unit_id != null) {
    const u = byId.get(state.org_structure.existing_org_unit_id);
    if (u) out.push({ ref: u.id, name: u.name, is_new: false, type: u.type });
  } else if (state.org_structure.mode === "new" && state.org_structure.new_org_unit.name.trim()) {
    out.push({
      ref: state.org_structure.new_org_unit.temp_id,
      name: state.org_structure.new_org_unit.name.trim(),
      is_new: true,
      type: state.org_structure.new_org_unit.type,
    });
  }
  for (const id of state.org_structure.participating_org_unit_ids) {
    if (out.some((item) => item.ref === id)) continue;
    const u = byId.get(id);
    if (u) out.push({ ref: u.id, name: u.name, is_new: false, type: u.type });
  }
  return out;
}

export type UnifiedSubsystemOption = {
  ref: string;
  name: string;
  org_unit_ref: OrgRef;
  parent_ref: string | null;
  source: "existing_clone" | "new";
  source_subsystem_id?: number;
  source_project_name?: string;
};

/** The names already used in this project for one department (a name is unique there, whatever its case). */
export function subsystemNameTaken(subsystems: UnifiedSubsystemOption[], orgUnitRef: OrgRef, name: string): boolean {
  const wanted = name.trim().toLowerCase();
  return subsystems.some(
    (item) => String(item.org_unit_ref) === String(orgUnitRef) && item.name.trim().toLowerCase() === wanted,
  );
}

/** Unified list of all chosen existing (cloned) subsystems + newly created subsystems. */
export function getAllStagedSubsystems(state: WizardState, bootstrap: WizardBootstrap): UnifiedSubsystemOption[] {
  const existingById = new Map(bootstrap.existing_subsystems.map((s) => [s.id, s]));
  const cloneRefBySrcId = new Map(
    state.subsystems.selected_existing_subsystems.map((c) => [c.source_subsystem_id, c.clone_ref]),
  );

  const existingList: UnifiedSubsystemOption[] = state.subsystems.selected_existing_subsystems.map((sel) => {
    const src = existingById.get(sel.source_subsystem_id);
    const parentClone =
      src?.parent_subsystem_id != null ? (cloneRefBySrcId.get(src.parent_subsystem_id) ?? null) : null;
    return {
      ref: sel.clone_ref,
      name: src?.name ?? `#${sel.source_subsystem_id}`,
      org_unit_ref: sel.org_unit_ref,
      parent_ref: parentClone,
      source: "existing_clone",
      source_subsystem_id: sel.source_subsystem_id,
      source_project_name: src?.project_name,
    };
  });

  const newList: UnifiedSubsystemOption[] = state.subsystems.new_subsystems.map((s) => ({
    ref: s.temp_id,
    name: s.name,
    org_unit_ref: s.org_unit_ref,
    parent_ref: s.parent_subsystem_ref ?? null,
    source: "new",
  }));

  return [...existingList, ...newList];
}

export type DepartmentRosterEntry = {
  member_id: number;
  first_name: string;
  last_name: string;
  email: string;
  role_id: number;
  role_name: string;
  role_type: string;
  member_level: "main" | "junior" | null;
};

/**
 * Resolve every active non-alumni member + role belonging to `deptId` by merging the
 * authoritative backend `bootstrap.department_members` catalog with live `activeClubMembers`.
 * Zero hardcoding: works identically for every existing club or technical department.
 */
export function getDepartmentActiveRoster(
  deptId: number,
  bootstrap: WizardBootstrap,
  activeClubMembers: Member[],
  today: string,
): DepartmentRosterEntry[] {
  const out: DepartmentRosterEntry[] = [];
  const seen = new Set<string>();

  for (const row of bootstrap.department_members?.[String(deptId)] ?? []) {
    const key = `${row.member_id}|${row.role_id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({
      member_id: row.member_id,
      first_name: row.first_name,
      last_name: row.last_name,
      email: row.email,
      role_id: row.role_id,
      role_name: row.role_name,
      role_type: row.role_type,
      member_level: row.member_level === "main" || row.member_level === "junior" ? row.member_level : null,
    });
  }

  for (const m of activeClubMembers) {
    const activeMs = currentMemberships(m.memberships, today);
    for (const ms of activeMs) {
      if (ms.org_unit.id !== deptId) continue;
      const key = `${m.id}|${ms.role.id}`;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push({
        member_id: m.id,
        first_name: m.first_name,
        last_name: m.last_name,
        email: m.email,
        role_id: ms.role.id,
        role_name: ms.role.name,
        role_type: ms.role.role_type,
        member_level: ms.member_level === "main" || ms.member_level === "junior" ? ms.member_level : null,
      });
    }
  }

  return out;
}

/** The roles this member already holds in the existing units of the draft. The project takes them as they are. */
export function rolesHeldInDepartments(
  member: Member,
  departments: ParticipatingDeptOption[],
  bootstrap: WizardBootstrap,
): { org_memberships: OrgMembershipAssign[]; project_members: ProjectMemberAssign[] } {
  const today = clubToday(new Date());
  const org_memberships: OrgMembershipAssign[] = [];
  const project_members: ProjectMemberAssign[] = [];
  for (const dept of departments) {
    if (dept.is_new || typeof dept.ref !== "number") continue;
    for (const entry of getDepartmentActiveRoster(dept.ref, bootstrap, [member], today)) {
      if (entry.member_id !== member.id) continue;
      org_memberships.push({
        member_ref: member.id,
        org_unit_ref: dept.ref,
        role_ref: entry.role_id,
        member_level: entry.member_level,
      });
      project_members.push(departmentMember(member.id, dept.ref, entry.role_id));
    }
  }
  return { org_memberships, project_members };
}

function departmentMember(member_ref: MemberRef, org_unit_ref: OrgRef, role_ref: RoleRef): ProjectMemberAssign {
  return { member_ref, role_ref, scope_type: "department", org_unit_ref, subsystem_ref: null };
}

function sameRole(
  a: { member_ref: MemberRef; org_unit_ref?: OrgRef | null; role_ref?: RoleRef | null; subsystem_ref?: string | null },
  b: typeof a,
): boolean {
  return (
    a.member_ref === b.member_ref &&
    String(a.org_unit_ref ?? "") === String(b.org_unit_ref ?? "") &&
    String(a.role_ref ?? "") === String(b.role_ref ?? "") &&
    (a.subsystem_ref ?? null) === (b.subsystem_ref ?? null)
  );
}

function withoutDuplicates<T>(rows: T[], same: (a: T, b: T) => boolean): T[] {
  return rows.filter((row, index) => rows.findIndex((other) => same(other, row)) === index);
}

/** Give a member one role in one department (membership of the unit and of the project), once. */
export function giveDepartmentRole(ma: MembersAssignmentsState, row: OrgMembershipAssign): MembersAssignmentsState {
  return {
    ...ma,
    existing_member_ids:
      typeof row.member_ref === "number" && !ma.existing_member_ids.includes(row.member_ref)
        ? [...ma.existing_member_ids, row.member_ref]
        : ma.existing_member_ids,
    org_memberships: withoutDuplicates([...ma.org_memberships, row], sameRole),
    project_members: withoutDuplicates(
      [...ma.project_members, departmentMember(row.member_ref, row.org_unit_ref, row.role_ref)],
      sameRole,
    ),
  };
}

/** Add a member to the project with the roles they already hold in the chosen departments. */
export function addMemberWithHeldRoles(
  ma: MembersAssignmentsState,
  member: Member,
  departments: ParticipatingDeptOption[],
  bootstrap: WizardBootstrap,
): MembersAssignmentsState {
  const held = rolesHeldInDepartments(member, departments, bootstrap);
  const added = ma.existing_member_ids.includes(member.id)
    ? ma
    : { ...ma, existing_member_ids: [...ma.existing_member_ids, member.id] };
  return held.org_memberships.reduce(giveDepartmentRole, added);
}

const sameUnit = (a: OrgRef | null | undefined, b: OrgRef | null | undefined) => String(a ?? "") === String(b ?? "");

/** Drop from the project the members who have nothing left to do in it. */
function withoutIdleMembers(ma: MembersAssignmentsState, memberRef: MemberRef): MembersAssignmentsState {
  const busy =
    ma.project_manager_ref === memberRef ||
    ma.org_memberships.some((row) => row.member_ref === memberRef) ||
    ma.project_members.some((row) => row.member_ref === memberRef);
  return busy ? ma : { ...ma, existing_member_ids: ma.existing_member_ids.filter((id) => id !== memberRef) };
}

/** Take a member out of one department of the project, with their subsystems there. */
export function removeFromDepartment(
  ma: MembersAssignmentsState,
  memberRef: MemberRef,
  orgUnitRef: OrgRef,
  subsystems: UnifiedSubsystemOption[],
): MembersAssignmentsState {
  const subRefs = new Set(subsystems.filter((s) => sameUnit(s.org_unit_ref, orgUnitRef)).map((s) => s.ref));
  const elsewhere = (row: { member_ref: MemberRef; org_unit_ref?: OrgRef | null }) =>
    !(row.member_ref === memberRef && sameUnit(row.org_unit_ref, orgUnitRef));
  return withoutIdleMembers(
    {
      ...ma,
      org_memberships: ma.org_memberships.filter(elsewhere),
      project_members: ma.project_members.filter(elsewhere),
      subsystem_assignments: ma.subsystem_assignments.filter(
        (row) => !(row.member_ref === memberRef && subRefs.has(row.subsystem_ref)),
      ),
    },
    memberRef,
  );
}

/**
 * Take one role of a member in a department. Their subsystems there stay as long as they keep a member role
 * (`memberRoleRefs`) in it.
 */
export function removeDepartmentRole(
  ma: MembersAssignmentsState,
  row: Pick<OrgMembershipAssign, "member_ref" | "org_unit_ref" | "role_ref">,
  memberRoleRefs: Set<string>,
  subsystems: UnifiedSubsystemOption[],
): MembersAssignmentsState {
  const left = ma.org_memberships.filter(
    (other) =>
      other.member_ref === row.member_ref && sameUnit(other.org_unit_ref, row.org_unit_ref) && !sameRole(other, row),
  );
  if (left.length === 0) return removeFromDepartment(ma, row.member_ref, row.org_unit_ref, subsystems);
  const keepsSubsystems = left.some((other) => memberRoleRefs.has(String(other.role_ref)));
  const subRefs = new Set(subsystems.filter((s) => sameUnit(s.org_unit_ref, row.org_unit_ref)).map((s) => s.ref));
  return {
    ...ma,
    org_memberships: ma.org_memberships.filter((other) => !sameRole(other, row)),
    project_members: ma.project_members.filter((other) => !sameRole(other, row)),
    subsystem_assignments: keepsSubsystems
      ? ma.subsystem_assignments
      : ma.subsystem_assignments.filter(
          (other) => !(other.member_ref === row.member_ref && subRefs.has(other.subsystem_ref)),
        ),
  };
}

/** Put one person in a place that only one person can hold, such as the head of a department; null empties it. */
export function setSoleHolder(
  ma: MembersAssignmentsState,
  place: { org_unit_ref: OrgRef; role_ref: RoleRef },
  memberRef: MemberRef | null,
  roleRefs: Set<string>,
  memberRoleRefs: Set<string>,
  subsystems: UnifiedSubsystemOption[],
): MembersAssignmentsState {
  const emptied = ma.org_memberships
    .filter((row) => sameUnit(row.org_unit_ref, place.org_unit_ref) && roleRefs.has(String(row.role_ref)))
    .reduce((next, row) => removeDepartmentRole(next, row, memberRoleRefs, subsystems), ma);
  return memberRef == null
    ? emptied
    : giveDepartmentRole(emptied, { member_ref: memberRef, ...place, member_level: null });
}

/** Name the Team Lead of a Program, who is also its project manager. The Team Manager is someone else. */
export function setTeamLead(
  ma: MembersAssignmentsState,
  board: { org_unit_ref: OrgRef; lead_role_ref: RoleRef; manager_role_ref: RoleRef | null },
  memberRef: MemberRef | null,
): MembersAssignmentsState {
  const { org_unit_ref, lead_role_ref, manager_role_ref } = board;
  const none = new Set<string>();
  let next: MembersAssignmentsState = { ...ma, project_manager_ref: null, project_manager_role_ref: null };
  if (memberRef != null && manager_role_ref != null) {
    next = removeDepartmentRole(next, { member_ref: memberRef, org_unit_ref, role_ref: manager_role_ref }, none, []);
  }
  next = setSoleHolder(
    next,
    { org_unit_ref, role_ref: lead_role_ref },
    memberRef,
    new Set([String(lead_role_ref)]),
    none,
    [],
  );
  const leads = (row: ProjectMemberAssign) =>
    memberRef != null &&
    row.member_ref === memberRef &&
    sameUnit(row.org_unit_ref, org_unit_ref) &&
    String(row.role_ref) === String(lead_role_ref);
  return {
    ...next,
    project_manager_ref: memberRef,
    project_manager_role_ref: memberRef != null ? lead_role_ref : null,
    project_members: next.project_members.map((row) =>
      leads(row)
        ? { ...row, is_project_manager: true }
        : row.is_project_manager
          ? { ...row, is_project_manager: false }
          : row,
    ),
  };
}

/** The level of a member in a department, also in its subsystems. */
export function setMemberLevel(
  ma: MembersAssignmentsState,
  memberRef: MemberRef,
  orgUnitRef: OrgRef,
  level: "main" | "junior",
  memberRoleRefs: Set<string>,
  subsystems: UnifiedSubsystemOption[],
): MembersAssignmentsState {
  const subRefs = new Set(subsystems.filter((s) => sameUnit(s.org_unit_ref, orgUnitRef)).map((s) => s.ref));
  return {
    ...ma,
    org_memberships: ma.org_memberships.map((row) =>
      row.member_ref === memberRef && sameUnit(row.org_unit_ref, orgUnitRef) && memberRoleRefs.has(String(row.role_ref))
        ? { ...row, member_level: level }
        : row,
    ),
    subsystem_assignments: ma.subsystem_assignments.map((row) =>
      row.member_ref === memberRef && subRefs.has(row.subsystem_ref) ? { ...row, member_level: level } : row,
    ),
  };
}

/**
 * The invited person turns out to be a member already: the member takes the place of the invitation and keeps
 * everything that was prepared for it (roles, subsystems, project manager).
 */
export function replaceInviteWithMember(
  ma: MembersAssignmentsState,
  email: string,
  memberId: number,
): MembersAssignmentsState {
  const invite = ma.new_members.find((row) => row.email.toLowerCase() === email.toLowerCase());
  if (!invite) return ma;
  const swap = <T extends { member_ref: MemberRef }>(row: T): T =>
    row.member_ref === invite.temp_id ? { ...row, member_ref: memberId } : row;
  return {
    ...ma,
    existing_member_ids: ma.existing_member_ids.includes(memberId)
      ? ma.existing_member_ids
      : [...ma.existing_member_ids, memberId],
    new_members: ma.new_members.filter((row) => row.temp_id !== invite.temp_id),
    project_manager_ref: ma.project_manager_ref === invite.temp_id ? memberId : ma.project_manager_ref,
    org_memberships: withoutDuplicates(ma.org_memberships.map(swap), sameRole),
    project_members: withoutDuplicates(ma.project_members.map(swap), sameRole),
    subsystem_assignments: withoutDuplicates(
      ma.subsystem_assignments.map(swap),
      (a, b) => a.member_ref === b.member_ref && a.subsystem_ref === b.subsystem_ref,
    ),
  };
}

/** The head and member roles that a brand new department starts with. */
export function startingRolesForDepartment(
  dept: { ref: OrgRef; name: string },
  roles: NewRoleSpec[],
  bootstrap: WizardBootstrap,
): NewRoleSpec[] {
  const groups = bootstrap.permission_groups.filter((g) => g.category === "operational");
  const added: NewRoleSpec[] = [];
  for (const [groupName, role_type, name] of [
    ["Department Heads", "head_of_department", `${dept.name} Lead`],
    ["Members", "member", `${dept.name} Member`],
  ] as const) {
    const group = groups.find((g) => g.name === groupName) ?? groups[0];
    const exists = [...roles, ...added].some(
      (r) =>
        (String(r.org_unit_ref) === String(dept.ref) && r.role_type === role_type) ||
        r.name.toLowerCase() === name.toLowerCase(),
    );
    if (!group || exists) continue;
    added.push({
      temp_id: nextTempId(
        "tmp-role-",
        [...roles, ...added].map((r) => r.temp_id),
      ),
      name,
      role_type,
      permission_group_id: group.id,
      org_unit_ref: dept.ref,
      subsystem_ref: null,
      can_be_project_manager: false,
      is_leadership: role_type === "head_of_department",
      is_project_specific: true,
    });
  }
  return added;
}

/**
 * Change the departments of the draft and keep the later steps in line: what belonged to a removed department goes
 * with it, and a new department gets its head and member roles.
 */
export function applyDepartments(
  state: WizardState,
  next: ChildDepartmentsState,
  bootstrap: WizardBootstrap,
): WizardState {
  const refsOf = (depts: ChildDepartmentsState) =>
    new Set([...depts.existing_org_unit_ids.map(String), ...depts.new_departments.map((d) => d.temp_id)]);
  const before = refsOf(state.child_departments);
  const after = refsOf(next);
  const gone = (ref: OrgRef | null | undefined) => ref != null && before.has(String(ref)) && !after.has(String(ref));

  const selected = state.subsystems.selected_existing_subsystems.filter((s) => !gone(s.org_unit_ref));
  const created = state.subsystems.new_subsystems.filter((s) => !gone(s.org_unit_ref));
  const subRefs = new Set([...selected.map((s) => s.clone_ref), ...created.map((s) => s.temp_id)]);

  let new_roles = state.roles.new_roles.filter((r) => !gone(r.org_unit_ref));
  if (state.basics.project_type === "technical" && bootstrap.rights.can_create_roles) {
    for (const dept of next.new_departments) {
      if (before.has(dept.temp_id) || isTeamBoardDepartmentSpec(dept)) continue;
      new_roles = [
        ...new_roles,
        ...startingRolesForDepartment({ ref: dept.temp_id, name: dept.name }, new_roles, bootstrap),
      ];
    }
  }

  const ma = state.members_assignments;
  return {
    ...state,
    child_departments: next,
    subsystems: { selected_existing_subsystems: selected, new_subsystems: created },
    roles: { ...state.roles, new_roles },
    members_assignments: {
      ...ma,
      org_memberships: ma.org_memberships.filter((row) => !gone(row.org_unit_ref)),
      project_members: ma.project_members.filter((row) => !gone(row.org_unit_ref)),
      subsystem_assignments: ma.subsystem_assignments.filter((row) => subRefs.has(row.subsystem_ref)),
    },
  };
}

/** Change the subsystems of the draft and drop the assignments to those that are no longer there. */
export function applySubsystems(state: WizardState, next: SubsystemsState): WizardState {
  const refs = new Set([
    ...next.selected_existing_subsystems.map((s) => s.clone_ref),
    ...next.new_subsystems.map((s) => s.temp_id),
  ]);
  const ma = state.members_assignments;
  return {
    ...state,
    subsystems: next,
    members_assignments: {
      ...ma,
      project_members: ma.project_members.filter((row) => !row.subsystem_ref || refs.has(row.subsystem_ref)),
      subsystem_assignments: ma.subsystem_assignments.filter((row) => refs.has(row.subsystem_ref)),
    },
  };
}

/** Change the roles of the draft: whoever had a removed role no longer has it. */
export function applyRoles(state: WizardState, next: RolesState): WizardState {
  const kept = new Set(next.new_roles.map((r) => r.temp_id));
  const gone = new Set(state.roles.new_roles.map((r) => r.temp_id).filter((id) => !kept.has(id)));
  if (gone.size === 0) return { ...state, roles: next };
  const ma = state.members_assignments;
  return {
    ...state,
    roles: next,
    members_assignments: {
      ...ma,
      project_manager_role_ref: gone.has(String(ma.project_manager_role_ref)) ? null : ma.project_manager_role_ref,
      org_memberships: ma.org_memberships.filter((row) => !gone.has(String(row.role_ref))),
      project_members: ma.project_members.filter((row) => !gone.has(String(row.role_ref ?? ""))),
    },
  };
}

/**
 * Change the basics. A Part takes the unit of its Program; a Program gets a new unit, named after it until someone
 * writes another name. What belonged to the previous unit goes.
 */
export function applyBasics(state: WizardState, next: BasicsState, bootstrap: WizardBootstrap): WizardState {
  if (next.project_type !== "technical") return { ...state, basics: next };
  const previous = state.basics;
  const org = state.org_structure;
  if (next.hierarchy_role === "part") {
    const program = bootstrap.technical_programs.find((p) => p.id === next.parent_project_id);
    const unitId = program?.org_unit_id ?? null;
    const moved: WizardState = {
      ...state,
      basics: { ...next, season_id: program?.season_id ?? null },
      org_structure: { ...org, mode: "existing", existing_org_unit_id: unitId },
    };
    const kept = org.mode === "existing" && org.existing_org_unit_id === unitId;
    return ensureProgramTeamBoardState(
      kept ? moved : applyDepartments(moved, { ...state.child_departments, existing_org_unit_ids: [] }, bootstrap),
      bootstrap,
      true,
    );
  }
  const unit = org.new_org_unit;
  const nameFollows = !unit.name.trim() || unit.name.trim() === previous.name.trim();
  const becameProgram = previous.hierarchy_role !== "program";
  const program: WizardState = {
    ...state,
    basics: { ...next, season_id: next.season_id ?? bootstrap.seasons[0]?.id ?? null },
    org_structure: {
      ...org,
      mode: "new",
      existing_org_unit_id: null,
      new_org_unit: {
        ...unit,
        name: nameFollows ? next.name : unit.name,
        temp_id: unit.temp_id || "tmp-org-1",
        type: "technical_team",
        parent_id: bootstrap.defaults.project_department_id,
      },
    },
  };
  return ensureProgramTeamBoardState(
    becameProgram
      ? applyDepartments(program, { ...state.child_departments, existing_org_unit_ids: [] }, bootstrap)
      : program,
    bootstrap,
    true,
    becameProgram,
  );
}

type CatalogRole = WizardBootstrap["roles"][number];

/** The roles linked to an existing department: heads and admins first, then members. */
export function rolesOfDepartment(deptId: number, bootstrap: WizardBootstrap): CatalogRole[] {
  const ids = new Set(bootstrap.department_roles?.[String(deptId)] ?? []);
  return bootstrap.roles
    .filter((r) => ids.has(r.id) && r.permission_group?.category !== "ranking")
    .sort((a, b) => Number(a.role_type === "member") - Number(b.role_type === "member"));
}

/** Whether an existing department already has its head: a department has only one. */
export function departmentHasHead(dept: ParticipatingDeptOption, bootstrap: WizardBootstrap): boolean {
  return (bootstrap.department_members?.[String(dept.ref)] ?? []).some((row) => row.role_type === "head_of_department");
}

/** The title of the head role a department already has, if any: it has only one. */
export function headRoleOf(
  dept: ParticipatingDeptOption,
  newRoles: NewRoleSpec[],
  bootstrap: WizardBootstrap,
): string | null {
  const existing =
    typeof dept.ref === "number"
      ? ((bootstrap.department_members?.[String(dept.ref)] ?? []).find((r) => r.role_type === "head_of_department")
          ?.role_name ?? rolesOfDepartment(dept.ref, bootstrap).find((r) => r.role_type === "head_of_department")?.name)
      : undefined;
  return (
    existing ??
    newRoles.find((r) => sameUnit(r.org_unit_ref, dept.ref) && r.role_type === "head_of_department")?.name ??
    null
  );
}
