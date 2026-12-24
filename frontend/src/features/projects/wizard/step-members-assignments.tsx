"use client";

import {
  CheckCircle2,
  Crown,
  GitBranch,
  MailCheck,
  Plus,
  Search,
  Trash2,
  UserPlus,
  Users,
  XCircle,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { Member, MemberLevel, OrgUnit, RoleType } from "@/features/members/api";
import { currentMemberships } from "@/features/members/memberships";
import { deriveDirectoryOrgFilters, descendantUnitIds, memberMatches } from "@/features/members/search";
import { clubToday } from "@/lib/dates";
import type { WizardBootstrap, WizardCheckEmailsResponse } from "../wizard-api";
import {
  buildDefaultAssignmentsForExistingMember,
  getDepartmentActiveRoster,
  isTeamBoardLeadRoleSpec,
  isTeamBoardManagerRoleSpec,
  type ParticipatingDeptOption,
  type UnifiedSubsystemOption,
} from "./wizard-state";
import {
  nextTempId,
  type MemberRef,
  type MembersAssignmentsState,
  type OrgRef,
  type RoleRef,
  type WizardState,
} from "./wizard-types";

type StepMembersAssignmentsProps = {
  isTech: boolean;
  state: WizardState;
  bootstrap: WizardBootstrap;
  allMembers: Member[];
  allOrgUnits: OrgUnit[];
  participatingDepts: ParticipatingDeptOption[];
  allSubsystems: UnifiedSubsystemOption[];
  emailCheck: WizardCheckEmailsResponse | null;
  checkingEmails: boolean;
  onCheckEmails: (emails: string[]) => void;
  onChange: (next: MembersAssignmentsState) => void;
};

type RoleOption = {
  ref: RoleRef;
  name: string;
  role_type: string;
  org_unit_ref: OrgRef | null;
  subsystem_ref: string | null;
  is_new: boolean;
};

export function StepMembersAssignments({
  isTech,
  state,
  bootstrap,
  allMembers,
  allOrgUnits,
  participatingDepts,
  allSubsystems,
  emailCheck,
  checkingEmails,
  onCheckEmails,
  onChange,
}: StepMembersAssignmentsProps) {
  const tW = useTranslations("Projects.wizard");
  const tDir = useTranslations("Directory");
  const tMem = useTranslations("Member");
  const today = clubToday(new Date());
  const ma = state.members_assignments;

  const chosenExistingDeptIds = useMemo(
    () =>
      new Set<number>(
        participatingDepts.filter((d) => !d.is_new && typeof d.ref === "number").map((d) => d.ref as number),
      ),
    [participatingDepts],
  );
  const chosenSourceSubIds = useMemo(
    () => new Set(state.subsystems.selected_existing_subsystems.map((s) => s.source_subsystem_id)),
    [state.subsystems.selected_existing_subsystems],
  );

  const activeClubMembers = useMemo(() => allMembers.filter((m) => m.status !== "alumni"), [allMembers]);
  const memberById = useMemo(() => new Map(allMembers.map((m) => [m.id, m])), [allMembers]);
  const deptNameByRef = useMemo(
    () => new Map(participatingDepts.map((d) => [String(d.ref), d.name])),
    [participatingDepts],
  );
  const subNameByRef = useMemo(() => new Map(allSubsystems.map((s) => [s.ref, s.name])), [allSubsystems]);

  const parentProgram = useMemo(
    () =>
      isTech && state.basics.hierarchy_role === "part" && state.basics.parent_project_id != null
        ? bootstrap.technical_programs.find((p) => p.id === state.basics.parent_project_id)
        : undefined,
    [bootstrap.technical_programs, isTech, state.basics.hierarchy_role, state.basics.parent_project_id],
  );

  // Members currently belonging to chosen existing departments, chosen existing subsystems, or parent Program
  const suggestedMemberIds = useMemo(() => {
    const ids = new Set<number>();
    for (const m of activeClubMembers) {
      const ms = currentMemberships(m.memberships, today);
      if (ms.some((row) => chosenExistingDeptIds.has(row.org_unit.id))) {
        ids.add(m.id);
      }
    }
    for (const deptId of chosenExistingDeptIds) {
      for (const row of bootstrap.department_members?.[String(deptId)] ?? []) {
        ids.add(row.member_id);
      }
    }
    for (const srcSub of bootstrap.existing_subsystems ?? []) {
      if (!chosenSourceSubIds.has(srcSub.id)) continue;
      for (const am of srcSub.active_members) {
        ids.add(am.member_id);
      }
    }
    for (const mid of parentProgram?.member_ids ?? []) {
      ids.add(mid);
    }
    return ids;
  }, [
    activeClubMembers,
    bootstrap.department_members,
    bootstrap.existing_subsystems,
    chosenExistingDeptIds,
    chosenSourceSubIds,
    parentProgram,
    today,
  ]);

  // Search & cascading directory filters across ALL ENP Racing Team members
  const dirFilters = useMemo(
    () => deriveDirectoryOrgFilters(allOrgUnits, activeClubMembers),
    [allOrgUnits, activeClubMembers],
  );
  const [browseScope, setBrowseScope] = useState<"suggested" | "all">(
    suggestedMemberIds.size > 0 && state.org_structure.mode === "existing" ? "suggested" : "all",
  );
  const [searchQuery, setSearchQuery] = useState("");
  const [primaryUnitId, setPrimaryUnitId] = useState<string>("");
  const [subUnitId, setSubUnitId] = useState<string>("");
  const [roleTypeFilter, setRoleTypeFilter] = useState<RoleType | "">("");
  const [levelFilter, setLevelFilter] = useState<MemberLevel | "">("");
  const [subFilterId, setSubFilterId] = useState<string>("");

  // Invite new member state
  const [showInviteForm, setShowInviteForm] = useState(false);
  const [invFirst, setInvFirst] = useState("");
  const [invLast, setInvLast] = useState("");
  const [invEmail, setInvEmail] = useState("");

  // Per-member inline role/subsystem assignment editor state
  const [editingMemberRef, setEditingMemberRef] = useState<string | null>(null);
  const [draftDeptRef, setDraftDeptRef] = useState<string>("");
  const [draftRoleRef, setDraftRoleRef] = useState<string>("");
  const [draftLevel, setDraftLevel] = useState<"main" | "junior">("main");
  const [draftSubRefs, setDraftSubRefs] = useState<string[]>([]);

  const isNewTechProgram = isTech && state.basics.hierarchy_role === "program" && state.org_structure.mode === "new";
  const programTeamBoardDept = isNewTechProgram ? participatingDepts.find((d) => d.is_team_board) : undefined;
  const programTeamLeadRole = isNewTechProgram
    ? state.roles.new_roles.find((r) => isTeamBoardLeadRoleSpec(r))
    : undefined;
  const programTeamManagerRole = isNewTechProgram
    ? state.roles.new_roles.find((r) => isTeamBoardManagerRoleSpec(r))
    : undefined;

  // Build available roles catalog (on new Technical Programs, strictly use Program's own staged roles!)
  const availableRoles = useMemo<RoleOption[]>(() => {
    const out: RoleOption[] = [];
    const seen = new Set<string>();
    const roleById = new Map(bootstrap.roles.map((r) => [r.id, r]));

    for (const nr of state.roles.new_roles) {
      seen.add(nr.temp_id);
      out.push({
        ref: nr.temp_id,
        name: nr.name,
        role_type: nr.role_type,
        org_unit_ref: nr.org_unit_ref,
        subsystem_ref: nr.subsystem_ref,
        is_new: true,
      });
    }
    if (isNewTechProgram) {
      return out;
    }
    for (const sr of state.roles.selected_roles) {
      const r = roleById.get(sr.role_id);
      if (!r) continue;
      const key = `${r.id}|${sr.org_unit_ref ?? ""}|${sr.subsystem_ref ?? ""}`;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push({
        ref: r.id,
        name: r.name,
        role_type: r.role_type,
        org_unit_ref: sr.org_unit_ref,
        subsystem_ref: sr.subsystem_ref,
        is_new: false,
      });
    }
    const linkedRoleIds = new Set<number>();
    for (const deptId of chosenExistingDeptIds) {
      for (const rid of bootstrap.department_roles?.[String(deptId)] ?? []) {
        linkedRoleIds.add(rid);
      }
    }
    const allowedScopes = isTech ? new Set(["technical"]) : new Set(["club"]);
    for (const r of bootstrap.roles) {
      if (r.permission_group?.category === "ranking") continue;
      if (!allowedScopes.has(r.scope) && !linkedRoleIds.has(r.id)) continue;
      if (out.some((item) => item.ref === r.id)) continue;
      out.push({
        ref: r.id,
        name: r.name,
        role_type: r.role_type,
        org_unit_ref: r.org_unit_id ?? null,
        subsystem_ref: null,
        is_new: false,
      });
    }
    return out;
  }, [bootstrap.department_roles, bootstrap.roles, chosenExistingDeptIds, isNewTechProgram, isTech, state.roles]);

  const roleNameAndType = useMemo(() => {
    const map = new Map<string, { name: string; role_type: string }>();
    for (const r of bootstrap.roles) {
      map.set(String(r.id), { name: r.name, role_type: r.role_type });
    }
    for (const rows of Object.values(bootstrap.department_members ?? {})) {
      for (const row of rows) {
        if (!map.has(String(row.role_id))) {
          map.set(String(row.role_id), { name: row.role_name, role_type: row.role_type });
        }
      }
    }
    for (const nr of state.roles.new_roles) {
      map.set(nr.temp_id, { name: nr.name, role_type: nr.role_type });
    }
    return map;
  }, [bootstrap.department_members, bootstrap.roles, state.roles.new_roles]);

  const fallbackMemberInfoById = useMemo(() => {
    const map = new Map<number, { first_name: string; last_name: string; email: string }>();
    for (const rows of Object.values(bootstrap.department_members ?? {})) {
      for (const row of rows) {
        if (!map.has(row.member_id)) {
          map.set(row.member_id, { first_name: row.first_name, last_name: row.last_name, email: row.email });
        }
      }
    }
    return map;
  }, [bootstrap.department_members]);

  const primaryUnitOptions = useMemo(
    () => [...dirFilters.club_departments, ...dirFilters.project_teams],
    [dirFilters.club_departments, dirFilters.project_teams],
  );
  const selectedPrimary = primaryUnitOptions.find((u) => String(u.id) === primaryUnitId);
  const subUnitOptions = selectedPrimary?.has_sub_unit_filter ? selectedPrimary.sub_units : [];

  const memberIdsInFilteredSub = useMemo(() => {
    if (!subFilterId) return null;
    const sub = (bootstrap.existing_subsystems ?? []).find((s) => String(s.id) === subFilterId);
    return new Set((sub?.active_members ?? []).map((am) => am.member_id));
  }, [bootstrap.existing_subsystems, subFilterId]);

  const filteredDirectoryMembers = useMemo(() => {
    const effectiveUnitId = subUnitId ? Number(subUnitId) : primaryUnitId ? Number(primaryUnitId) : null;
    const unitScopeIds = effectiveUnitId != null ? descendantUnitIds(allOrgUnits, effectiveUnitId) : null;

    return activeClubMembers.filter((m) => {
      if (browseScope === "suggested" && suggestedMemberIds.size > 0 && !suggestedMemberIds.has(m.id)) {
        return false;
      }
      if (memberIdsInFilteredSub && !memberIdsInFilteredSub.has(m.id)) {
        return false;
      }
      if (searchQuery.trim() && !memberMatches(m, searchQuery, today, allOrgUnits)) {
        return false;
      }
      const activeMs = currentMemberships(m.memberships, today);
      if (unitScopeIds || roleTypeFilter || levelFilter) {
        const matchesMembership = activeMs.some((ms) => {
          if (unitScopeIds && !unitScopeIds.has(ms.org_unit.id)) return false;
          if (roleTypeFilter && ms.role.role_type !== roleTypeFilter) return false;
          if (roleTypeFilter === "member" && levelFilter && ms.member_level !== levelFilter) return false;
          return true;
        });
        if (!matchesMembership) return false;
      }
      return true;
    });
  }, [
    activeClubMembers,
    allOrgUnits,
    browseScope,
    levelFilter,
    memberIdsInFilteredSub,
    primaryUnitId,
    roleTypeFilter,
    searchQuery,
    subUnitId,
    suggestedMemberIds,
    today,
  ]);

  // Add an existing member with automatic default role & subsystem assignments!
  function addExistingMember(m: Member) {
    if (ma.existing_member_ids.includes(m.id)) return;
    const defaults = buildDefaultAssignmentsForExistingMember(m, state, bootstrap, isTech);

    const nextOrgMs = [...ma.org_memberships];
    for (const item of defaults.org_memberships) {
      const dup = nextOrgMs.some(
        (x) =>
          x.member_ref === item.member_ref &&
          String(x.org_unit_ref) === String(item.org_unit_ref) &&
          String(x.role_ref) === String(item.role_ref),
      );
      if (!dup) nextOrgMs.push(item);
    }

    const nextPm = [...ma.project_members];
    for (const item of defaults.project_members) {
      const dup = nextPm.some(
        (x) =>
          x.member_ref === item.member_ref &&
          String(x.org_unit_ref ?? "") === String(item.org_unit_ref ?? "") &&
          String(x.role_ref ?? "") === String(item.role_ref ?? "") &&
          (x.subsystem_ref ?? null) === (item.subsystem_ref ?? null),
      );
      if (!dup) nextPm.push(item);
    }

    const nextSubs = [...ma.subsystem_assignments];
    for (const item of defaults.subsystem_assignments) {
      const dup = nextSubs.some((x) => x.member_ref === item.member_ref && x.subsystem_ref === item.subsystem_ref);
      if (!dup) nextSubs.push(item);
    }

    onChange({
      ...ma,
      existing_member_ids: [...ma.existing_member_ids, m.id],
      org_memberships: nextOrgMs,
      project_members: nextPm,
      subsystem_assignments: nextSubs,
    });
  }

  // 1-click load all existing members (head / board / members) AND their exact roles for a chosen existing department.
  // Merges missing dept roles & subsystem assignments even for members already present in the project roster!
  function loadExistingDepartmentTeam(deptId: number) {
    const deptRoster = getDepartmentActiveRoster(deptId, bootstrap, activeClubMembers, today);
    if (deptRoster.length === 0) return;

    const existingIdSet = new Set(ma.existing_member_ids);
    const newlyAddedIds: number[] = [];
    const nextOrgMs = [...ma.org_memberships];
    const nextPm = [...ma.project_members];
    const nextSubs = [...ma.subsystem_assignments];

    const pushOrgMs = (memberId: number, orgUnitId: number, roleId: number, level: "main" | "junior" | null) => {
      if (
        !nextOrgMs.some(
          (x) =>
            x.member_ref === memberId &&
            String(x.org_unit_ref) === String(orgUnitId) &&
            String(x.role_ref) === String(roleId),
        )
      ) {
        nextOrgMs.push({
          member_ref: memberId,
          org_unit_ref: orgUnitId,
          role_ref: roleId,
          member_level: level,
        });
      }
      if (
        !nextPm.some(
          (x) =>
            x.member_ref === memberId &&
            String(x.org_unit_ref ?? "") === String(orgUnitId) &&
            String(x.role_ref ?? "") === String(roleId) &&
            (x.subsystem_ref ?? null) === null,
        )
      ) {
        nextPm.push({
          member_ref: memberId,
          role_ref: roleId,
          scope_type: "department",
          org_unit_ref: orgUnitId,
          subsystem_ref: null,
        });
      }
    };

    const existingSubById = isTech ? new Map(bootstrap.existing_subsystems.map((s) => [s.id, s])) : null;
    const processedMemberIds = new Set<number>();

    for (const entry of deptRoster) {
      if (!existingIdSet.has(entry.member_id)) {
        existingIdSet.add(entry.member_id);
        newlyAddedIds.push(entry.member_id);
      }
      pushOrgMs(entry.member_id, deptId, entry.role_id, entry.member_level);

      // Also merge any active assignments for this member in other chosen depts & chosen subsystems
      if (!processedMemberIds.has(entry.member_id)) {
        processedMemberIds.add(entry.member_id);
        const fullMember = memberById.get(entry.member_id);
        if (fullMember) {
          const defaults = buildDefaultAssignmentsForExistingMember(fullMember, state, bootstrap, isTech, [deptId]);
          for (const item of defaults.org_memberships) {
            if (typeof item.org_unit_ref === "number" && typeof item.role_ref === "number") {
              pushOrgMs(entry.member_id, item.org_unit_ref, item.role_ref, item.member_level ?? null);
            }
          }
          for (const item of defaults.subsystem_assignments) {
            if (!nextSubs.some((x) => x.member_ref === item.member_ref && x.subsystem_ref === item.subsystem_ref)) {
              nextSubs.push(item);
            }
          }
        } else if (isTech && existingSubById) {
          for (const sel of state.subsystems.selected_existing_subsystems) {
            if (sel.org_unit_ref !== deptId) continue;
            const src = existingSubById.get(sel.source_subsystem_id);
            const hit = src?.active_members.find((am) => am.member_id === entry.member_id);
            if (!hit) continue;
            const lvl: "main" | "junior" = hit.member_level === "junior" ? "junior" : "main";
            if (!nextSubs.some((x) => x.member_ref === entry.member_id && x.subsystem_ref === sel.clone_ref)) {
              nextSubs.push({ member_ref: entry.member_id, subsystem_ref: sel.clone_ref, member_level: lvl });
            }
          }
        }
      }
    }

    onChange({
      ...ma,
      // Prepend newly added department members so they appear immediately at the top of the roster list!
      existing_member_ids: [...newlyAddedIds, ...ma.existing_member_ids],
      org_memberships: nextOrgMs,
      project_members: nextPm,
      subsystem_assignments: nextSubs,
    });
  }

  // 1-click load all active members from the parent Technical Program into a child Part
  function loadParentProgramTeam() {
    if (!parentProgram || parentProgram.member_ids.length === 0) return;
    const existingIdSet = new Set(ma.existing_member_ids);
    const newlyAddedIds: number[] = [];
    const nextOrgMs = [...ma.org_memberships];
    const nextPm = [...ma.project_members];
    const nextSubs = [...ma.subsystem_assignments];

    for (const mid of parentProgram.member_ids) {
      if (!existingIdSet.has(mid)) {
        existingIdSet.add(mid);
        newlyAddedIds.push(mid);
      }
      const fullMember = memberById.get(mid);
      if (!fullMember) continue;
      const defaults = buildDefaultAssignmentsForExistingMember(fullMember, state, bootstrap, isTech);
      for (const item of defaults.org_memberships) {
        if (
          !nextOrgMs.some(
            (x) =>
              x.member_ref === item.member_ref &&
              String(x.org_unit_ref) === String(item.org_unit_ref) &&
              String(x.role_ref) === String(item.role_ref),
          )
        ) {
          nextOrgMs.push(item);
        }
      }
      for (const item of defaults.project_members) {
        if (
          !nextPm.some(
            (x) =>
              x.member_ref === item.member_ref &&
              String(x.org_unit_ref ?? "") === String(item.org_unit_ref ?? "") &&
              String(x.role_ref ?? "") === String(item.role_ref ?? "") &&
              (x.subsystem_ref ?? null) === (item.subsystem_ref ?? null),
          )
        ) {
          nextPm.push(item);
        }
      }
      for (const item of defaults.subsystem_assignments) {
        if (!nextSubs.some((x) => x.member_ref === item.member_ref && x.subsystem_ref === item.subsystem_ref)) {
          nextSubs.push(item);
        }
      }
    }

    onChange({
      ...ma,
      existing_member_ids: [...newlyAddedIds, ...ma.existing_member_ids],
      org_memberships: nextOrgMs,
      project_members: nextPm,
      subsystem_assignments: nextSubs,
    });
  }

  function removeMemberFromProject(memberRef: MemberRef) {
    onChange({
      ...ma,
      existing_member_ids:
        typeof memberRef === "number"
          ? ma.existing_member_ids.filter((id) => id !== memberRef)
          : ma.existing_member_ids,
      new_members:
        typeof memberRef === "string" ? ma.new_members.filter((nm) => nm.temp_id !== memberRef) : ma.new_members,
      project_manager_ref: ma.project_manager_ref === memberRef ? null : ma.project_manager_ref,
      org_memberships: ma.org_memberships.filter((x) => x.member_ref !== memberRef),
      project_members: ma.project_members.filter((x) => x.member_ref !== memberRef),
      subsystem_assignments: ma.subsystem_assignments.filter((x) => x.member_ref !== memberRef),
    });
  }

  function stageNewInvite() {
    const f = invFirst.trim();
    const l = invLast.trim();
    const e = invEmail.trim().toLowerCase();
    if (!f || !l || !e) return;
    const tid = nextTempId(
      "tmp-mem-",
      ma.new_members.map((m) => m.temp_id),
    );
    onChange({
      ...ma,
      new_members: [...ma.new_members, { temp_id: tid, first_name: f, last_name: l, email: e }],
    });
    setInvFirst("");
    setInvLast("");
    setInvEmail("");
  }

  function openAssignEditor(memberRef: MemberRef) {
    const defaultDept = participatingDepts[0] ? String(participatingDepts[0].ref) : "";
    setEditingMemberRef(String(memberRef));
    setDraftDeptRef(defaultDept);
    setDraftRoleRef("");
    setDraftLevel("main");
    setDraftSubRefs([]);
  }

  /** Canonical Program Team Lead = Project Manager setter (single assignment, zero duplication). */
  function assignProgramTeamLead(memberRef: MemberRef | null) {
    if (!programTeamBoardDept || !programTeamLeadRole) {
      onChange({ ...ma, project_manager_ref: memberRef });
      return;
    }
    const boardKey = String(programTeamBoardDept.ref);
    const leadKey = String(programTeamLeadRole.temp_id);
    const mgrKey = programTeamManagerRole ? String(programTeamManagerRole.temp_id) : null;

    // Clear any previous Team Lead assignment on Team Board, and ensure the chosen Team Lead is not also Team Manager.
    const nextOrgMs = ma.org_memberships.filter((x) => {
      if (String(x.org_unit_ref) !== boardKey) return true;
      if (String(x.role_ref) === leadKey) return false;
      if (memberRef != null && mgrKey && String(x.role_ref) === mgrKey && x.member_ref === memberRef) return false;
      return true;
    });
    const nextPm = ma.project_members
      .filter((x) => {
        if (String(x.org_unit_ref ?? "") === boardKey && String(x.role_ref ?? "") === leadKey) return false;
        if (
          memberRef != null &&
          mgrKey &&
          String(x.org_unit_ref ?? "") === boardKey &&
          String(x.role_ref ?? "") === mgrKey &&
          x.member_ref === memberRef
        ) {
          return false;
        }
        return true;
      })
      .map((x) => (x.is_project_manager ? { ...x, is_project_manager: false } : x));

    let nextExistingIds = ma.existing_member_ids;
    if (memberRef != null) {
      if (typeof memberRef === "number" && !nextExistingIds.includes(memberRef)) {
        nextExistingIds = [...nextExistingIds, memberRef];
      }
      nextOrgMs.push({
        member_ref: memberRef,
        org_unit_ref: programTeamBoardDept.ref,
        role_ref: programTeamLeadRole.temp_id,
        member_level: null,
      });
      nextPm.push({
        member_ref: memberRef,
        role_ref: programTeamLeadRole.temp_id,
        scope_type: "department",
        org_unit_ref: programTeamBoardDept.ref,
        subsystem_ref: null,
        is_project_manager: true,
      });
    }

    onChange({
      ...ma,
      existing_member_ids: nextExistingIds,
      project_manager_ref: memberRef,
      project_manager_role_ref: memberRef != null ? programTeamLeadRole.temp_id : null,
      org_memberships: nextOrgMs,
      project_members: nextPm,
    });
  }

  /** Optional Program Team Manager setter (distinct from Team Lead, never mandatory or auto-assigned). */
  function assignProgramTeamManager(memberRef: MemberRef | null) {
    if (!programTeamBoardDept || !programTeamManagerRole) return;
    if (memberRef != null && memberRef === ma.project_manager_ref) return;
    const boardKey = String(programTeamBoardDept.ref);
    const mgrKey = String(programTeamManagerRole.temp_id);

    const nextOrgMs = ma.org_memberships.filter(
      (x) => !(String(x.org_unit_ref) === boardKey && String(x.role_ref) === mgrKey),
    );
    const nextPm = ma.project_members.filter(
      (x) => !(String(x.org_unit_ref ?? "") === boardKey && String(x.role_ref ?? "") === mgrKey),
    );
    let nextExistingIds = ma.existing_member_ids;
    if (memberRef != null) {
      if (typeof memberRef === "number" && !nextExistingIds.includes(memberRef)) {
        nextExistingIds = [...nextExistingIds, memberRef];
      }
      nextOrgMs.push({
        member_ref: memberRef,
        org_unit_ref: programTeamBoardDept.ref,
        role_ref: programTeamManagerRole.temp_id,
        member_level: null,
      });
      nextPm.push({
        member_ref: memberRef,
        role_ref: programTeamManagerRole.temp_id,
        scope_type: "department",
        org_unit_ref: programTeamBoardDept.ref,
        subsystem_ref: null,
        is_project_manager: false,
      });
    }

    onChange({
      ...ma,
      existing_member_ids: nextExistingIds,
      org_memberships: nextOrgMs,
      project_members: nextPm,
    });
  }

  const currentTeamManagerRef: MemberRef | null = useMemo(() => {
    if (!programTeamBoardDept || !programTeamManagerRole) return null;
    const boardKey = String(programTeamBoardDept.ref);
    const mgrKey = String(programTeamManagerRole.temp_id);
    const match = ma.org_memberships.find(
      (x) => String(x.org_unit_ref) === boardKey && String(x.role_ref) === mgrKey,
    );
    return match ? match.member_ref : null;
  }, [ma.org_memberships, programTeamBoardDept, programTeamManagerRole]);

  function commitRoleAssignment(memberRef: MemberRef) {
    if (!draftDeptRef || !draftRoleRef) return;
    const parsedDept: OrgRef = /^\d+$/.test(draftDeptRef) ? Number(draftDeptRef) : draftDeptRef;
    const parsedRole: RoleRef = /^\d+$/.test(draftRoleRef) ? Number(draftRoleRef) : draftRoleRef;

    // Route canonical Program Team Lead / Team Manager roles through single-source handlers (zero duplicates!)
    if (
      programTeamBoardDept &&
      String(parsedDept) === String(programTeamBoardDept.ref) &&
      programTeamLeadRole &&
      String(parsedRole) === String(programTeamLeadRole.temp_id)
    ) {
      assignProgramTeamLead(memberRef);
      setDraftRoleRef("");
      setDraftSubRefs([]);
      return;
    }
    if (
      programTeamBoardDept &&
      String(parsedDept) === String(programTeamBoardDept.ref) &&
      programTeamManagerRole &&
      String(parsedRole) === String(programTeamManagerRole.temp_id)
    ) {
      assignProgramTeamManager(memberRef);
      setDraftRoleRef("");
      setDraftSubRefs([]);
      return;
    }

    const rmeta = roleNameAndType.get(String(parsedRole));
    const isMemberRole = rmeta?.role_type === "member";

    const nextOrgMs = [...ma.org_memberships];
    if (
      !nextOrgMs.some(
        (x) =>
          x.member_ref === memberRef &&
          String(x.org_unit_ref) === String(parsedDept) &&
          String(x.role_ref) === String(parsedRole),
      )
    ) {
      nextOrgMs.push({
        member_ref: memberRef,
        org_unit_ref: parsedDept,
        role_ref: parsedRole,
        member_level: isMemberRole ? draftLevel : null,
      });
    }

    const nextPm = [...ma.project_members];
    const nextSubs = [...ma.subsystem_assignments];

    if (isTech && isMemberRole && draftSubRefs.length > 0) {
      for (const sref of draftSubRefs) {
        if (!nextSubs.some((x) => x.member_ref === memberRef && x.subsystem_ref === sref)) {
          nextSubs.push({
            member_ref: memberRef,
            subsystem_ref: sref,
            member_level: draftLevel,
          });
        }
        if (
          !nextPm.some(
            (x) =>
              x.member_ref === memberRef &&
              String(x.role_ref ?? "") === String(parsedRole) &&
              String(x.org_unit_ref ?? "") === String(parsedDept) &&
              x.subsystem_ref === sref,
          )
        ) {
          nextPm.push({
            member_ref: memberRef,
            role_ref: parsedRole,
            scope_type: "subsystem",
            org_unit_ref: parsedDept,
            subsystem_ref: sref,
          });
        }
      }
    } else if (
      !nextPm.some(
        (x) =>
          x.member_ref === memberRef &&
          String(x.role_ref ?? "") === String(parsedRole) &&
          String(x.org_unit_ref ?? "") === String(parsedDept) &&
          (x.subsystem_ref ?? null) === null,
      )
    ) {
      nextPm.push({
        member_ref: memberRef,
        role_ref: parsedRole,
        scope_type: "department",
        org_unit_ref: parsedDept,
        subsystem_ref: null,
      });
    }

    onChange({
      ...ma,
      org_memberships: nextOrgMs,
      project_members: nextPm,
      subsystem_assignments: nextSubs,
    });
    setDraftRoleRef("");
    setDraftSubRefs([]);
  }

  // Live completeness coverage summary (matches backend validation 100%, including Program Team Board rules)
  const deptCoverage = useMemo(() => {
    return participatingDepts.map((dept) => {
      const deptKey = String(dept.ref);
      const deptAssignments = ma.org_memberships.filter((x) => String(x.org_unit_ref) === deptKey);
      if (isNewTechProgram && dept.is_team_board) {
        const hasLead = Boolean(
          ma.project_manager_ref != null ||
            (programTeamLeadRole &&
              deptAssignments.some((x) => String(x.role_ref) === String(programTeamLeadRole.temp_id))),
        );
        return { dept, hasHead: hasLead, hasMember: hasLead, isProgramBoard: true };
      }
      const distinctAdminRefs = new Set<string>();
      let hasHead = false;
      let hasRegularMember = false;
      for (const x of deptAssignments) {
        const rtype = roleNameAndType.get(String(x.role_ref))?.role_type;
        if (rtype === "head_of_department" || rtype === "admin") {
          hasHead = true;
          if (rtype === "admin") {
            distinctAdminRefs.add(String(x.member_ref));
          }
        } else if (rtype === "member") {
          hasRegularMember = true;
        }
      }
      const hasSubMember = ma.subsystem_assignments.some((sa) => {
        const sub = allSubsystems.find((s) => s.ref === sa.subsystem_ref);
        return sub && String(sub.org_unit_ref) === deptKey;
      });
      const hasMember = hasRegularMember || hasSubMember || distinctAdminRefs.size >= 2;
      return { dept, hasHead, hasMember, isProgramBoard: false };
    });
  }, [
    allSubsystems,
    isNewTechProgram,
    ma.org_memberships,
    ma.project_manager_ref,
    ma.subsystem_assignments,
    participatingDepts,
    programTeamLeadRole,
    roleNameAndType,
  ]);

  // Live (loaded / total) count for each existing department quick-load button
  const deptLoadCounts = useMemo(() => {
    const map = new Map<number, { loaded: number; total: number }>();
    for (const deptId of chosenExistingDeptIds) {
      const roster = getDepartmentActiveRoster(deptId, bootstrap, activeClubMembers, today);
      const totalPairs = new Set(roster.map((r) => `${r.member_id}|${r.role_id}`));
      let loaded = 0;
      for (const r of roster) {
        const hasRole = ma.org_memberships.some(
          (oms) =>
            oms.member_ref === r.member_id &&
            String(oms.org_unit_ref) === String(deptId) &&
            String(oms.role_ref) === String(r.role_id),
        );
        if (hasRole) loaded += 1;
      }
      map.set(deptId, { loaded, total: totalPairs.size });
    }
    return map;
  }, [activeClubMembers, bootstrap, chosenExistingDeptIds, ma.org_memberships, today]);

  const subCoverage = useMemo(() => {
    const childrenByParent = new Map<string, string[]>();
    for (const s of allSubsystems) {
      if (s.parent_ref) {
        childrenByParent.set(s.parent_ref, [...(childrenByParent.get(s.parent_ref) ?? []), s.ref]);
      }
    }
    function countEffective(ref: string, seen = new Set<string>()): number {
      if (seen.has(ref)) return 0;
      seen.add(ref);
      const direct = ma.subsystem_assignments.filter((sa) => sa.subsystem_ref === ref).length;
      const children = childrenByParent.get(ref) ?? [];
      if (children.length === 0) return direct;
      return direct + children.reduce((acc, c) => acc + countEffective(c, seen), 0);
    }
    return allSubsystems.map((sub) => ({ sub, count: countEffective(sub.ref) }));
  }, [allSubsystems, ma.subsystem_assignments]);

  const rosterCards: Array<{
    ref: MemberRef;
    name: string;
    subtitle: string;
    isNew: boolean;
  }> = [
    ...ma.existing_member_ids.map((id) => {
      const m = memberById.get(id) ?? fallbackMemberInfoById.get(id);
      return {
        ref: id,
        name: m ? `${m.first_name} ${m.last_name}` : `#${id}`,
        subtitle: m?.email ?? "",
        isNew: false,
      };
    }),
    ...ma.new_members.map((nm) => ({
      ref: nm.temp_id,
      name: `${nm.first_name} ${nm.last_name}`,
      subtitle: nm.email,
      isNew: true,
    })),
  ];

  const candidatePmChoices = [
    ...activeClubMembers.map((m) => ({ ref: String(m.id), label: `${m.first_name} ${m.last_name}` })),
    ...ma.new_members.map((m) => ({
      ref: m.temp_id,
      label: `${m.first_name} ${m.last_name} (${m.email})`,
    })),
  ];

  const subsInDraftDept = draftDeptRef ? allSubsystems.filter((s) => String(s.org_unit_ref) === draftDeptRef) : [];
  const isMemberDraftRole = Boolean(draftRoleRef && roleNameAndType.get(draftRoleRef)?.role_type === "member");

  return (
    <div className="space-y-6">
      {/* 1. Mandatory Project Manager (Team Lead on Programs) + Optional Team Manager + Live Coverage */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-3 rounded-lg border border-line bg-canvas/50 p-4">
          <SelectField
            label={
              isNewTechProgram && programTeamLeadRole
                ? tW("mandatoryTeamLead", { role: programTeamLeadRole.name })
                : tW("mandatoryPm")
            }
            required
            value={ma.project_manager_ref != null ? String(ma.project_manager_ref) : ""}
            onChange={(e) => {
              const val = e.target.value;
              const parsed: MemberRef | null = val ? (/^\d+$/.test(val) ? Number(val) : val) : null;
              if (isNewTechProgram) {
                assignProgramTeamLead(parsed);
              } else {
                onChange({
                  ...ma,
                  project_manager_ref: parsed,
                });
              }
            }}
          >
            <option value="">
              {isNewTechProgram && programTeamLeadRole
                ? tW("chooseTeamLead", { role: programTeamLeadRole.name })
                : tW("choosePm")}
            </option>
            {candidatePmChoices.map((c) => (
              <option key={c.ref} value={c.ref}>
                {c.label}
              </option>
            ))}
          </SelectField>

          {isNewTechProgram && programTeamManagerRole ? (
            <SelectField
              label={tW("optionalTeamManager", { role: programTeamManagerRole.name })}
              value={currentTeamManagerRef != null ? String(currentTeamManagerRef) : ""}
              onChange={(e) => {
                const val = e.target.value;
                const parsed: MemberRef | null = val ? (/^\d+$/.test(val) ? Number(val) : val) : null;
                assignProgramTeamManager(parsed);
              }}
            >
              <option value="">{tW("chooseOptionalTeamManager")}</option>
              {candidatePmChoices
                .filter((c) => c.ref !== String(ma.project_manager_ref ?? ""))
                .map((c) => (
                  <option key={c.ref} value={c.ref}>
                    {c.label}
                  </option>
                ))}
            </SelectField>
          ) : null}
        </div>

        <div className="space-y-2 rounded-lg border border-line bg-canvas/50 p-4">
          <p className="text-xs font-semibold tracking-wider text-muted uppercase">{tW("liveCoverageTitle")}</p>
          <div className="flex flex-wrap gap-1.5">
            {deptCoverage.map(({ dept, hasHead, hasMember, isProgramBoard }) => {
              const ok = hasHead && hasMember;
              const leadLabel = programTeamLeadRole?.name ?? "Team Lead";
              return (
                <span
                  key={String(dept.ref)}
                  className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-2xs font-medium ${
                    ok
                      ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                      : "border-amber-300 bg-amber-50 text-amber-900"
                  }`}
                >
                  {ok ? (
                    <CheckCircle2 className="size-3" aria-hidden="true" />
                  ) : (
                    <XCircle className="size-3" aria-hidden="true" />
                  )}
                  <span>{dept.name}:</span>
                  <span>
                    {isProgramBoard
                      ? hasHead
                        ? `${leadLabel} ✓`
                        : `${leadLabel} ✗`
                      : `${hasHead ? "Head ✓" : "Head ✗"} · ${hasMember ? "Member ✓" : "Member ✗"}`}
                  </span>
                </span>
              );
            })}
            {subCoverage.map(({ sub, count }) => (
              <span
                key={sub.ref}
                className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-2xs font-medium ${
                  count > 0
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                    : "border-amber-300 bg-amber-50 text-amber-900"
                }`}
              >
                {count > 0 ? (
                  <CheckCircle2 className="size-3" aria-hidden="true" />
                ) : (
                  <XCircle className="size-3" aria-hidden="true" />
                )}
                <span>
                  {sub.name} ({count})
                </span>
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* 2. Find & Add Existing ENP Racing Team Members OR Invite New Members */}
      <div className="space-y-4 rounded-xl border border-line bg-canvas/30 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            {suggestedMemberIds.size > 0 ? (
              <button
                type="button"
                onClick={() => setBrowseScope("suggested")}
                className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors ${
                  browseScope === "suggested"
                    ? "border-navy bg-navy text-white"
                    : "border-line bg-surface text-ink hover:border-navy"
                }`}
              >
                {tW("suggestedMembersTab", { count: String(suggestedMemberIds.size) })}
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => setBrowseScope("all")}
              className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors ${
                browseScope === "all"
                  ? "border-navy bg-navy text-white"
                  : "border-line bg-surface text-ink hover:border-navy"
              }`}
            >
              {tW("allClubMembersTab", { count: String(activeClubMembers.length) })}
            </button>
          </div>
          <Button type="button" variant="secondary" size="sm" onClick={() => setShowInviteForm((v) => !v)}>
            <UserPlus className="size-4" aria-hidden="true" />
            {tW("inviteMember")}
          </Button>
        </div>

        {/* Quick 1-click load existing department head + members & parent Program team */}
        {chosenExistingDeptIds.size > 0 || (parentProgram && parentProgram.member_ids.length > 0) ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-2xs font-semibold text-muted uppercase">{tW("quickLoadDeptTeam")}:</span>
            {parentProgram && parentProgram.member_ids.length > 0 ? (
              <Button type="button" variant="secondary" size="sm" onClick={loadParentProgramTeam}>
                <GitBranch className="size-3.5 text-racing" aria-hidden="true" />
                <span>{tW("loadParentProgramTeam", { program: parentProgram.name })}</span>
                <span className="text-2xs opacity-75">
                  ({parentProgram.member_ids.filter((id) => ma.existing_member_ids.includes(id)).length}/
                  {parentProgram.member_ids.length})
                </span>
              </Button>
            ) : null}
            {participatingDepts
              .filter((d) => !d.is_new && typeof d.ref === "number")
              .map((dept) => {
                const deptId = dept.ref as number;
                const counts = deptLoadCounts.get(deptId) ?? { loaded: 0, total: 0 };
                const fullyLoaded = counts.total > 0 && counts.loaded >= counts.total;
                return (
                  <Button
                    key={String(dept.ref)}
                    type="button"
                    variant={fullyLoaded ? "secondary" : "ghost"}
                    size="sm"
                    disabled={counts.total === 0}
                    onClick={() => loadExistingDepartmentTeam(deptId)}
                  >
                    {fullyLoaded ? (
                      <CheckCircle2 className="size-3.5 text-emerald-700" aria-hidden="true" />
                    ) : (
                      <Users className="size-3.5" aria-hidden="true" />
                    )}
                    <span>{dept.name}</span>
                    <span className="text-2xs opacity-75">
                      ({counts.loaded}/{counts.total})
                    </span>
                  </Button>
                );
              })}
          </div>
        ) : null}

        {/* Collapsible Invite New Member Panel */}
        {showInviteForm ? (
          <div className="space-y-3 rounded-lg border border-navy/30 bg-surface p-3.5">
            <div className="grid gap-3 sm:grid-cols-3">
              <TextField label={tW("firstName")} value={invFirst} onChange={(e) => setInvFirst(e.target.value)} />
              <TextField label={tW("lastName")} value={invLast} onChange={(e) => setInvLast(e.target.value)} />
              <TextField
                label={tW("email")}
                type="email"
                valueDir="ltr"
                value={invEmail}
                onChange={(e) => setInvEmail(e.target.value)}
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={!invFirst.trim() || !invLast.trim() || !invEmail.trim()}
                onClick={stageNewInvite}
              >
                <Plus className="size-4" aria-hidden="true" />
                {tW("addInviteToRoster")}
              </Button>
              {ma.new_members.length > 0 ? (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  loading={checkingEmails}
                  onClick={() => onCheckEmails(ma.new_members.map((m) => m.email))}
                >
                  <MailCheck className="size-4" aria-hidden="true" />
                  {tW("checkEmails")}
                </Button>
              ) : null}
            </div>
            {emailCheck && emailCheck.existing.length > 0 ? (
              <div className="space-y-1.5 rounded-md border border-racing/30 bg-racing/5 p-2.5 text-xs">
                {emailCheck.existing.map((hit) => {
                  const matchedMember = memberById.get(hit.member_id);
                  return (
                    <div key={hit.email} className="flex flex-wrap items-center justify-between gap-2">
                      <span>
                        <strong>{hit.email}</strong> — {hit.first_name} {hit.last_name} ({tW("emailExisting")})
                      </span>
                      {matchedMember ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={() => {
                            addExistingMember(matchedMember);
                            onChange({
                              ...ma,
                              existing_member_ids: ma.existing_member_ids.includes(matchedMember.id)
                                ? ma.existing_member_ids
                                : [...ma.existing_member_ids, matchedMember.id],
                              new_members: ma.new_members.filter((nm) => nm.email !== hit.email),
                            });
                          }}
                        >
                          {tW("useExistingMemberInstead")}
                        </Button>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            ) : null}
          </div>
        ) : null}

        {/* Search & Cascading Filters over ALL ENP Racing Team members */}
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search className="pointer-events-none absolute start-3 top-9 size-4 text-muted" aria-hidden="true" />
            <TextField
              label={tW("searchMembersLabel")}
              placeholder={tW("searchMembersPlaceholder")}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
          <SelectField
            label={tDir("unitLabel")}
            value={primaryUnitId}
            onChange={(e) => {
              setPrimaryUnitId(e.target.value);
              setSubUnitId("");
            }}
          >
            <option value="">{dirFilters.root?.name ?? "ENP Racing Team"}</option>
            {primaryUnitOptions.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </SelectField>
          {subUnitOptions.length > 0 ? (
            <SelectField label={tDir("subUnitLabel")} value={subUnitId} onChange={(e) => setSubUnitId(e.target.value)}>
              <option value="">{tDir("allSubUnits", { unit: selectedPrimary?.name ?? "" })}</option>
              {subUnitOptions.map((su) => (
                <option key={su.id} value={su.id}>
                  {su.name}
                </option>
              ))}
            </SelectField>
          ) : null}
          <SelectField
            label={tDir("roleTypeLabel")}
            value={roleTypeFilter}
            onChange={(e) => {
              const next = e.target.value as RoleType | "";
              setRoleTypeFilter(next);
              if (next !== "member") setLevelFilter("");
            }}
          >
            <option value="">{tDir("allRoleTypes")}</option>
            <option value="member">{tMem("roleTypes.member")}</option>
            <option value="head_of_department">{tMem("roleTypes.head_of_department")}</option>
            <option value="admin">{tMem("roleTypes.admin")}</option>
          </SelectField>
          {roleTypeFilter === "member" ? (
            <SelectField
              label={tDir("levelLabel")}
              value={levelFilter}
              onChange={(e) => setLevelFilter(e.target.value as MemberLevel | "")}
            >
              <option value="">{tDir("allLevels")}</option>
              <option value="main">{tMem("levels.main")}</option>
              <option value="junior">{tMem("levels.junior")}</option>
            </SelectField>
          ) : null}
          {(bootstrap.existing_subsystems?.length ?? 0) > 0 ? (
            <SelectField
              label={tW("subsystemFilterLabel")}
              value={subFilterId}
              onChange={(e) => setSubFilterId(e.target.value)}
            >
              <option value="">{tW("allSubsystemsOption")}</option>
              {bootstrap.existing_subsystems.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.org_unit_name})
                </option>
              ))}
            </SelectField>
          ) : null}
        </div>

        {/* Filtered Member Picker Results */}
        <div className="max-h-60 divide-y divide-line overflow-y-auto rounded-lg border border-line bg-surface">
          {filteredDirectoryMembers.length === 0 ? (
            <p className="p-4 text-center text-xs text-muted">{tW("noMatchingMembers")}</p>
          ) : (
            filteredDirectoryMembers.slice(0, 40).map((m) => {
              const added = ma.existing_member_ids.includes(m.id);
              const activeMs = currentMemberships(m.memberships, today);
              const summary = activeMs.map((ms) => `${ms.role.name} · ${ms.org_unit.name}`).join(" | ");
              const isSuggested = suggestedMemberIds.has(m.id);
              return (
                <div key={m.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-ink">
                        {m.first_name} {m.last_name}
                      </span>
                      {isSuggested ? <Badge tone="info">{tW("inSelectedUnitsBadge")}</Badge> : null}
                    </div>
                    <p className="truncate text-2xs text-muted">{summary || m.email}</p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant={added ? "ghost" : "secondary"}
                    disabled={added}
                    onClick={() => addExistingMember(m)}
                  >
                    {added ? tW("addedBadge") : tW("addButton")}
                  </Button>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* 3. Added Project Roster & Multi-Role / Multi-Subsystem / Multi-Department Assignments */}
      <div className="space-y-3 border-t border-line pt-4">
        <h3 className="flex items-center gap-2 text-xs font-semibold tracking-wider text-muted uppercase">
          <Users className="size-3.5 text-racing" aria-hidden="true" />
          {tW("projectRosterTitle", { count: String(rosterCards.length) })}
        </h3>

        {rosterCards.length === 0 ? (
          <p className="text-sm text-muted">{tW("noMembersAddedYet")}</p>
        ) : (
          <ul className="space-y-3">
            {rosterCards.map((card) => {
              const isPm = ma.project_manager_ref === card.ref;
              const memOrgMs = ma.org_memberships.filter((x) => x.member_ref === card.ref);
              const memSubs = ma.subsystem_assignments.filter((x) => x.member_ref === card.ref);
              const isEditing = editingMemberRef === String(card.ref);
              const emailAvail = card.isNew && emailCheck?.available.includes(card.subtitle);
              const emailInv = card.isNew && emailCheck?.invalid.includes(card.subtitle);
              const emailDup = card.isNew && emailCheck?.existing.some((e) => e.email === card.subtitle);

              return (
                <li key={String(card.ref)} className="space-y-3 rounded-lg border border-line bg-surface p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-ink">{card.name}</span>
                        <Badge tone={card.isNew ? "info" : "neutral"}>
                          {card.isNew ? tW("newInviteBadge") : tW("existingBadge")}
                        </Badge>
                        {isPm ? (
                          <Badge tone="strong">
                            <Crown className="me-1 inline size-3" aria-hidden="true" />
                            {isNewTechProgram && programTeamLeadRole
                              ? tW("teamLeadBadge", { role: programTeamLeadRole.name })
                              : tW("pmShortBadge")}
                          </Badge>
                        ) : null}
                        {emailAvail ? <Badge tone="success">{tW("emailAvailable")}</Badge> : null}
                        {emailDup ? <Badge tone="danger">{tW("emailExisting")}</Badge> : null}
                        {emailInv ? <Badge tone="danger">{tW("emailInvalid")}</Badge> : null}
                      </div>
                      {card.subtitle ? <p className="text-xs text-muted">{card.subtitle}</p> : null}
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {!isPm ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            isNewTechProgram
                              ? assignProgramTeamLead(card.ref)
                              : onChange({ ...ma, project_manager_ref: card.ref })
                          }
                        >
                          <Crown className="size-3.5" aria-hidden="true" />
                          {isNewTechProgram && programTeamLeadRole
                            ? tW("setAsTeamLeadPm", { role: programTeamLeadRole.name })
                            : tW("setAsPm")}
                        </Button>
                      ) : null}
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={() => (isEditing ? setEditingMemberRef(null) : openAssignEditor(card.ref))}
                      >
                        <Plus className="size-3.5" aria-hidden="true" />
                        {tW("assignRoleAction")}
                      </Button>
                      <button
                        type="button"
                        className="inline-flex items-center gap-1 text-xs font-medium text-racing hover:underline"
                        onClick={() => removeMemberFromProject(card.ref)}
                      >
                        <Trash2 className="size-3.5" aria-hidden="true" />
                        {tW("removeItem")}
                      </button>
                    </div>
                  </div>

                  {/* Assigned Department Roles */}
                  <div className="flex flex-wrap gap-1.5">
                    {memOrgMs.map((oms, idx) => {
                      const deptName = deptNameByRef.get(String(oms.org_unit_ref)) ?? String(oms.org_unit_ref);
                      const rinfo = roleNameAndType.get(String(oms.role_ref));
                      return (
                        <span
                          key={`oms-${idx}`}
                          className="inline-flex items-center gap-1.5 rounded-md border border-line bg-canvas px-2.5 py-1 text-xs text-ink"
                        >
                          <span className="font-medium">{rinfo?.name ?? String(oms.role_ref)}</span>
                          <span className="text-muted">· {deptName}</span>
                          {oms.member_level ? <Badge tone="neutral">{oms.member_level}</Badge> : null}
                          <button
                            type="button"
                            aria-label={tW("removeItem")}
                            className="text-racing hover:opacity-75"
                            onClick={() => {
                              if (
                                isNewTechProgram &&
                                programTeamBoardDept &&
                                programTeamLeadRole &&
                                String(oms.org_unit_ref) === String(programTeamBoardDept.ref) &&
                                String(oms.role_ref) === String(programTeamLeadRole.temp_id)
                              ) {
                                assignProgramTeamLead(null);
                                return;
                              }
                              onChange({
                                ...ma,
                                org_memberships: ma.org_memberships.filter((x) => x !== oms),
                                project_members: ma.project_members.filter(
                                  (pm) =>
                                    !(
                                      pm.member_ref === oms.member_ref &&
                                      String(pm.org_unit_ref ?? "") === String(oms.org_unit_ref) &&
                                      String(pm.role_ref ?? "") === String(oms.role_ref)
                                    ),
                                ),
                              });
                            }}
                          >
                            ×
                          </button>
                        </span>
                      );
                    })}
                    {memSubs.map((sa, idx) => {
                      const sname = subNameByRef.get(sa.subsystem_ref) ?? sa.subsystem_ref;
                      return (
                        <span
                          key={`sub-${idx}`}
                          className="inline-flex items-center gap-1.5 rounded-md border border-navy/30 bg-navy/5 px-2.5 py-1 text-xs text-navy"
                        >
                          <span className="font-medium">{sname}</span>
                          <span className="text-2xs opacity-80">({sa.member_level})</span>
                          <button
                            type="button"
                            aria-label={tW("removeItem")}
                            className="text-racing hover:opacity-75"
                            onClick={() =>
                              onChange({
                                ...ma,
                                subsystem_assignments: ma.subsystem_assignments.filter((x) => x !== sa),
                                project_members: ma.project_members.filter(
                                  (pm) => !(pm.member_ref === sa.member_ref && pm.subsystem_ref === sa.subsystem_ref),
                                ),
                              })
                            }
                          >
                            ×
                          </button>
                        </span>
                      );
                    })}
                    {memOrgMs.length === 0 && memSubs.length === 0 ? (
                      <span className="text-xs text-muted">{tW("noAssignmentsForMemberYet")}</span>
                    ) : null}
                  </div>

                  {/* Inline Add Role & Multi-Subsystem Assignment Form */}
                  {isEditing ? (
                    <div className="space-y-3 rounded-lg border border-navy/30 bg-canvas/50 p-3">
                      <div className={`grid gap-2.5 ${isMemberDraftRole ? "sm:grid-cols-3" : "sm:grid-cols-2"}`}>
                        <SelectField
                          label={tW("subsystemDept")}
                          value={draftDeptRef}
                          onChange={(e) => {
                            setDraftDeptRef(e.target.value);
                            setDraftSubRefs([]);
                          }}
                        >
                          <option value="">{tW("chooseDeptOption")}</option>
                          {participatingDepts.map((d) => (
                            <option key={String(d.ref)} value={String(d.ref)}>
                              {d.name}
                            </option>
                          ))}
                        </SelectField>
                        <SelectField
                          label={tW("roleName")}
                          value={draftRoleRef}
                          onChange={(e) => {
                            const nextRole = e.target.value;
                            setDraftRoleRef(nextRole);
                            if (roleNameAndType.get(nextRole)?.role_type !== "member") {
                              setDraftSubRefs([]);
                            }
                          }}
                        >
                          <option value="">{tW("chooseRoleOption")}</option>
                          {availableRoles
                            .filter(
                              (r) => r.org_unit_ref == null || !draftDeptRef || String(r.org_unit_ref) === draftDeptRef,
                            )
                            .map((r, rIdx) => (
                              <option key={`${String(r.ref)}-${rIdx}`} value={String(r.ref)}>
                                {r.name} ({r.role_type})
                              </option>
                            ))}
                        </SelectField>
                        {isMemberDraftRole ? (
                          <SelectField
                            label={tDir("levelLabel")}
                            value={draftLevel}
                            onChange={(e) => setDraftLevel(e.target.value as "main" | "junior")}
                          >
                            <option value="main">{tMem("levels.main")}</option>
                            <option value="junior">{tMem("levels.junior")}</option>
                          </SelectField>
                        ) : null}
                      </div>

                      {isTech && isMemberDraftRole && subsInDraftDept.length > 0 ? (
                        <div className="space-y-1.5">
                          <p className="text-2xs font-semibold text-muted uppercase">
                            {tW("assignSubsystemsMultiHint")}
                          </p>
                          <div className="flex flex-wrap gap-2">
                            {subsInDraftDept.map((sub) => {
                              const checked = draftSubRefs.includes(sub.ref);
                              return (
                                <label
                                  key={sub.ref}
                                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-line bg-surface px-2.5 py-1 text-xs"
                                >
                                  <input
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() =>
                                      setDraftSubRefs(
                                        checked
                                          ? draftSubRefs.filter((r) => r !== sub.ref)
                                          : [...draftSubRefs, sub.ref],
                                      )
                                    }
                                  />
                                  <span>{sub.name}</span>
                                </label>
                              );
                            })}
                          </div>
                        </div>
                      ) : null}

                      <div className="flex justify-end gap-2">
                        <Button type="button" size="sm" variant="ghost" onClick={() => setEditingMemberRef(null)}>
                          {tW("closeEditor")}
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          disabled={!draftDeptRef || !draftRoleRef}
                          onClick={() => commitRoleAssignment(card.ref)}
                        >
                          <Plus className="size-3.5" aria-hidden="true" />
                          {tW("saveAssignment")}
                        </Button>
                      </div>
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
