"use client";

import { Check, GitBranch, Lock, Plus, Shield, Sparkles, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { WizardBootstrap } from "../wizard-api";
import {
  GROUP_NAME_TO_ROLE_TYPE,
  PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID,
  isTeamBoardLeadRoleSpec,
  isTeamBoardManagerRoleSpec,
  type ParticipatingDeptOption,
  type UnifiedSubsystemOption,
} from "./wizard-state";
import {
  nextTempId,
  type BasicsState,
  type NewRoleSpec,
  type OrgRef,
  type OrgStructureState,
  type RolesState,
} from "./wizard-types";

type StepRolesProps = {
  isTech: boolean;
  basics: BasicsState;
  orgStep: OrgStructureState;
  rolesStep: RolesState;
  bootstrap: WizardBootstrap;
  participatingDepts: ParticipatingDeptOption[];
  allSubsystems: UnifiedSubsystemOption[];
  onChange: (next: RolesState) => void;
};

export function StepRoles({
  isTech,
  basics,
  orgStep,
  rolesStep,
  bootstrap,
  participatingDepts,
  allSubsystems,
  onChange,
}: StepRolesProps) {
  const t = useTranslations("Projects");
  const tW = useTranslations("Projects.wizard");

  const operationalGroups = useMemo(
    () => bootstrap.permission_groups.filter((g) => g.category === "operational"),
    [bootstrap.permission_groups],
  );
  const membersGroup = operationalGroups.find((g) => g.name === "Members") ?? operationalGroups[0];
  const headsGroup = operationalGroups.find((g) => g.name === "Department Heads") ?? operationalGroups[0];

  const [newRoleName, setNewRoleName] = useState("");
  const [newRoleGroupId, setNewRoleGroupId] = useState(String(membersGroup?.id ?? ""));
  const [newRoleDept, setNewRoleDept] = useState(participatingDepts[0] ? String(participatingDepts[0].ref) : "");
  const [newRoleSub, setNewRoleSub] = useState("");
  const [newRoleCanPm, setNewRoleCanPm] = useState(false);

  const roleById = useMemo(() => new Map(bootstrap.roles.map((r) => [r.id, r])), [bootstrap.roles]);
  const deptNameByRef = useMemo(
    () => new Map(participatingDepts.map((d) => [String(d.ref), d.name])),
    [participatingDepts],
  );
  const subNameByRef = useMemo(() => new Map(allSubsystems.map((s) => [s.ref, s.name])), [allSubsystems]);

  // Roles linked to chosen existing departments (from active memberships / scoped roles)
  const linkedRolesByDept = useMemo(() => {
    const out: Array<{ dept: ParticipatingDeptOption; roles: WizardBootstrap["roles"] }> = [];
    for (const dept of participatingDepts) {
      if (dept.is_new || typeof dept.ref !== "number") continue;
      const ids = bootstrap.department_roles?.[String(dept.ref)] ?? [];
      const resolved = ids
        .map((id) => roleById.get(id))
        .filter((r): r is WizardBootstrap["roles"][number] => Boolean(r));
      if (resolved.length > 0) {
        out.push({ dept, roles: resolved });
      }
    }
    return out;
  }, [bootstrap.department_roles, participatingDepts, roleById]);

  // Parent Program project-scoped roles reusable by a child Part
  const parentProgram =
    isTech && basics.hierarchy_role === "part" && basics.parent_project_id != null
      ? bootstrap.technical_programs.find((p) => p.id === basics.parent_project_id)
      : undefined;

  const parentProgramRoles = useMemo(() => {
    if (!parentProgram) return [];
    return bootstrap.roles.filter(
      (r) => r.project_id === parentProgram.id && r.permission_group?.category !== "ranking",
    );
  }, [bootstrap.roles, parentProgram]);

  // Scope-compatible catalog roles (excluding roles already surfaced in linkedRolesByDept to avoid duplicates)
  const linkedRoleIds = useMemo(
    () => new Set(linkedRolesByDept.flatMap((group) => group.roles.map((r) => r.id))),
    [linkedRolesByDept],
  );
  const compatibleCatalogRoles = useMemo(() => {
    const allowedScopes = isTech ? new Set(["technical"]) : new Set(["club"]);
    return bootstrap.roles.filter(
      (r) =>
        !linkedRoleIds.has(r.id) &&
        r.project_id == null &&
        allowedScopes.has(r.scope) &&
        r.permission_group?.category !== "ranking",
    );
  }, [bootstrap.roles, isTech, linkedRoleIds]);

  const subsystemsForSelectedDept = useMemo(
    () => (newRoleDept ? allSubsystems.filter((s) => String(s.org_unit_ref) === newRoleDept) : []),
    [allSubsystems, newRoleDept],
  );
  const selectedNewRoleGroup = operationalGroups.find((g) => String(g.id) === newRoleGroupId);
  const isMemberNewRole =
    ((selectedNewRoleGroup && GROUP_NAME_TO_ROLE_TYPE[selectedNewRoleGroup.name]) || "member") === "member";

  function isSelectedRole(roleId: number, orgUnitRef: OrgRef | null, subsystemRef: string | null = null) {
    return rolesStep.selected_roles.some(
      (sr) =>
        sr.role_id === roleId &&
        String(sr.org_unit_ref ?? "") === String(orgUnitRef ?? "") &&
        (sr.subsystem_ref ?? null) === subsystemRef,
    );
  }

  function toggleExistingRole(roleId: number, orgUnitRef: OrgRef | null, subsystemRef: string | null = null) {
    if (isSelectedRole(roleId, orgUnitRef, subsystemRef)) {
      onChange({
        ...rolesStep,
        selected_roles: rolesStep.selected_roles.filter(
          (sr) =>
            !(
              sr.role_id === roleId &&
              String(sr.org_unit_ref ?? "") === String(orgUnitRef ?? "") &&
              (sr.subsystem_ref ?? null) === subsystemRef
            ),
        ),
      });
    } else {
      onChange({
        ...rolesStep,
        selected_roles: [
          ...rolesStep.selected_roles,
          { role_id: roleId, org_unit_ref: orgUnitRef, subsystem_ref: subsystemRef },
        ],
      });
    }
  }

  function addNewRole() {
    const cleaned = newRoleName.trim();
    if (!cleaned || !newRoleGroupId) return;
    const pgId = Number(newRoleGroupId);
    const pg = operationalGroups.find((g) => g.id === pgId);
    const derivedType = (pg && GROUP_NAME_TO_ROLE_TYPE[pg.name]) || "member";
    const parsedDept: OrgRef | null = newRoleDept
      ? /^\d+$/.test(newRoleDept)
        ? Number(newRoleDept)
        : newRoleDept
      : null;
    const tid = nextTempId(
      "tmp-role-",
      rolesStep.new_roles.map((r) => r.temp_id),
    );
    const created: NewRoleSpec = {
      temp_id: tid,
      name: cleaned,
      role_type: derivedType,
      permission_group_id: pgId,
      org_unit_ref: parsedDept,
      subsystem_ref: isTech && derivedType === "member" && newRoleSub ? newRoleSub : null,
      can_be_project_manager: newRoleCanPm || pg?.name === "Project Managers",
      is_leadership: derivedType === "admin" || derivedType === "head_of_department",
      is_project_specific: true,
    };
    onChange({
      ...rolesStep,
      new_roles: [...rolesStep.new_roles, created],
    });
    setNewRoleName("");
    setNewRoleSub("");
    setNewRoleCanPm(false);
  }

  function quickAddDefaultRolesForDept(dept: ParticipatingDeptOption) {
    if (!headsGroup || !membersGroup) return;
    const existingIds = rolesStep.new_roles.map((r) => r.temp_id);
    const existingNames = new Set(rolesStep.new_roles.map((r) => r.name.toLowerCase()));
    const toAdd: NewRoleSpec[] = [];

    const headName = `${dept.name} Lead`;
    if (!existingNames.has(headName.toLowerCase())) {
      const tid = nextTempId("tmp-role-", [...existingIds, ...toAdd.map((r) => r.temp_id)]);
      toAdd.push({
        temp_id: tid,
        name: headName,
        role_type: "head_of_department",
        permission_group_id: headsGroup.id,
        org_unit_ref: dept.ref,
        subsystem_ref: null,
        can_be_project_manager: false,
        is_leadership: true,
        is_project_specific: true,
      });
    }

    const memberName = `${dept.name} Member`;
    if (!existingNames.has(memberName.toLowerCase())) {
      const tid = nextTempId("tmp-role-", [...existingIds, ...toAdd.map((r) => r.temp_id)]);
      toAdd.push({
        temp_id: tid,
        name: memberName,
        role_type: "member",
        permission_group_id: membersGroup.id,
        org_unit_ref: dept.ref,
        subsystem_ref: null,
        can_be_project_manager: false,
        is_leadership: false,
        is_project_specific: true,
      });
    }

    if (toAdd.length > 0) {
      onChange({
        ...rolesStep,
        new_roles: [...rolesStep.new_roles, ...toAdd],
      });
    }
  }

  const isNewTechProgram = isTech && basics.hierarchy_role === "program" && orgStep.mode === "new";
  const teamBoardDept = participatingDepts.find((d) => d.is_team_board);
  const nonBoardNewDepts = participatingDepts.filter((d) => d.is_new && !d.is_team_board);
  const nonBoardDepts = participatingDepts.filter((d) => !d.is_team_board);

  const teamLeadStaged = rolesStep.new_roles.find((r) => isTeamBoardLeadRoleSpec(r));
  const teamManagerStaged = rolesStep.new_roles.find((r) => isTeamBoardManagerRoleSpec(r));
  const teamBoardDefaults = bootstrap.program_team_board_defaults;

  function toggleOptionalTeamManagerRole() {
    if (!teamBoardDept) return;
    if (teamManagerStaged) {
      onChange({
        ...rolesStep,
        new_roles: rolesStep.new_roles.filter((r) => !isTeamBoardManagerRoleSpec(r)),
      });
    } else {
      const adminsGroup = operationalGroups.find((g) => g.name === "Admins") ?? operationalGroups[0];
      const mgrCfg = teamBoardDefaults?.team_manager_role;
      const added: NewRoleSpec = {
        temp_id: PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID,
        name: mgrCfg?.name || "Team Manager",
        role_type: "admin",
        permission_group_id: mgrCfg?.permission_group_id ?? adminsGroup?.id ?? 0,
        org_unit_ref: teamBoardDept.ref,
        subsystem_ref: null,
        can_be_project_manager: false,
        is_leadership: true,
        is_project_specific: true,
        is_team_board_manager: true,
      };
      onChange({
        ...rolesStep,
        new_roles: [...rolesStep.new_roles, added],
      });
    }
  }

  return (
    <div className="space-y-6">
      {/* 0. Predefined Team Board Roles for Technical Programs (Team Lead mandatory, Team Manager optional) */}
      {isNewTechProgram && teamBoardDept ? (
        <div className="space-y-3 rounded-lg border border-navy/30 bg-navy/5 p-4">
          <div className="space-y-0.5">
            <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wider text-navy uppercase">
              <Shield className="size-3.5 text-racing" aria-hidden="true" />
              {tW("teamBoardPredefinedRolesTitle", { board: teamBoardDept.name })}
            </h3>
            <p className="text-xs text-muted">{tW("teamBoardPredefinedRolesHint")}</p>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2">
            <div className="flex items-center justify-between gap-2 rounded-lg border border-navy/30 bg-surface px-3 py-2.5">
              <div className="space-y-0.5">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-sm font-semibold text-ink">
                    {teamLeadStaged?.name ?? teamBoardDefaults?.team_lead_role.name ?? "Team Lead"}
                  </span>
                  <Badge tone="strong">
                    <Lock className="me-1 inline size-3" aria-hidden="true" />
                    {tW("mandatoryPmRoleBadge")}
                  </Badge>
                </div>
                <p className="text-2xs text-muted">{teamBoardDept.name} · admin</p>
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 rounded-lg border border-line bg-surface px-3 py-2.5">
              <div className="space-y-0.5">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-sm font-semibold text-ink">
                    {teamManagerStaged?.name ?? teamBoardDefaults?.team_manager_role.name ?? "Team Manager"}
                  </span>
                  <Badge tone="neutral">{tW("optionalRoleBadge")}</Badge>
                </div>
                <p className="text-2xs text-muted">{teamBoardDept.name} · admin</p>
              </div>
              <Button type="button" size="sm" variant={teamManagerStaged ? "secondary" : "primary"} onClick={toggleOptionalTeamManagerRole}>
                {teamManagerStaged ? tW("removeItem") : tW("includeOptionalRole")}
              </Button>
            </div>
          </div>
        </div>
      ) : null}

      {/* 1. Roles Linked to Chosen Existing Departments */}
      {linkedRolesByDept.length > 0 ? (
        <div className="space-y-3">
          <div>
            <h3 className="text-xs font-semibold tracking-wider text-muted uppercase">
              {tW("linkedExistingRolesTitle")}
            </h3>
            <p className="mt-0.5 text-xs text-muted">{tW("linkedExistingRolesHint")}</p>
          </div>
          <div className="space-y-3">
            {linkedRolesByDept.map(({ dept, roles }) => (
              <div key={String(dept.ref)} className="space-y-2 rounded-lg border border-line bg-canvas/40 p-3">
                <span className="text-xs font-semibold text-navy">{dept.name}</span>
                <div className="flex flex-wrap gap-2">
                  {roles.map((r) => {
                    const picked = isSelectedRole(r.id, dept.ref, null);
                    return (
                      <button
                        key={`${dept.ref}-${r.id}`}
                        type="button"
                        onClick={() => toggleExistingRole(r.id, dept.ref, null)}
                        className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                          picked
                            ? "border-navy bg-navy text-white"
                            : "border-line bg-surface text-ink hover:border-navy"
                        }`}
                      >
                        {picked ? (
                          <Check className="size-3" aria-hidden="true" />
                        ) : (
                          <Plus className="size-3" aria-hidden="true" />
                        )}
                        <span>{r.name}</span>
                        <span className="text-2xs opacity-80">({r.role_type})</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {/* 1a. Parent Program Roles (reusable directly by a child Part) */}
      {parentProgram && parentProgramRoles.length > 0 ? (
        <div className="space-y-2 rounded-lg border border-navy/30 bg-navy/5 p-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-navy">
            <GitBranch className="size-3.5 text-racing" aria-hidden="true" />
            <span>{tW("parentProgramRolesTitle", { program: parentProgram.name })}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {parentProgramRoles.map((r) => {
              const targetRef =
                r.org_unit_id != null && participatingDepts.some((d) => d.ref === r.org_unit_id)
                  ? r.org_unit_id
                  : (participatingDepts[0]?.ref ?? null);
              const picked = isSelectedRole(r.id, targetRef, null);
              return (
                <button
                  key={`parent-${r.id}`}
                  type="button"
                  onClick={() => toggleExistingRole(r.id, targetRef, null)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    picked ? "border-navy bg-navy text-white" : "border-line bg-surface text-ink hover:border-navy"
                  }`}
                >
                  {picked ? (
                    <Check className="size-3" aria-hidden="true" />
                  ) : (
                    <Plus className="size-3" aria-hidden="true" />
                  )}
                  <span>{r.name}</span>
                  <span className="text-2xs opacity-80">({r.role_type})</span>
                </button>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* 1b. Quick Head + Member Role Generator for Non-Team-Board Operational Departments */}
      {(orgStep.mode === "new" || nonBoardNewDepts.length > 0) && nonBoardDepts.length > 0 ? (
        <div className="space-y-2 rounded-lg border border-line bg-canvas/50 p-3">
          <p className="flex items-center gap-1.5 text-xs font-semibold text-navy">
            <Sparkles className="size-3.5 text-racing" aria-hidden="true" />
            {tW("quickRolesForNewDeptsTitle")}
          </p>
          <p className="text-xs text-muted">{tW("quickRolesForNewDeptsHint")}</p>
          <div className="flex flex-wrap gap-2 pt-1">
            {(nonBoardNewDepts.length > 0 ? nonBoardNewDepts : nonBoardDepts).map((dept) => (
              <Button
                key={String(dept.ref)}
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => quickAddDefaultRolesForDept(dept)}
              >
                <Plus className="size-3.5" aria-hidden="true" />
                {tW("quickAddHeadAndMemberRoles", { dept: dept.name })}
              </Button>
            ))}
          </div>
        </div>
      ) : null}

      {/* 1c. Scope-Compatible Catalog Roles (hidden on new Technical Programs — Requirement 3) */}
      {!isNewTechProgram && compatibleCatalogRoles.length > 0 ? (
        <div className="space-y-2 border-t border-line pt-4">
          <h3 className="text-xs font-semibold tracking-wider text-muted uppercase">{tW("catalogRolesTitle")}</h3>
          <div className="flex flex-wrap gap-2">
            {compatibleCatalogRoles.map((r) => {
              const picked = isSelectedRole(r.id, null, null);
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => toggleExistingRole(r.id, null, null)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    picked ? "border-navy bg-navy text-white" : "border-line bg-surface text-ink hover:border-navy"
                  }`}
                >
                  {picked ? (
                    <Check className="size-3" aria-hidden="true" />
                  ) : (
                    <Plus className="size-3" aria-hidden="true" />
                  )}
                  <span>{r.name}</span>
                </button>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* 2. Create New Custom Role Scoped to Department or Subsystem */}
      <div className="space-y-3 border-t border-line pt-4">
        <h3 className="text-xs font-semibold tracking-wider text-muted uppercase">{tW("createScopedRoleTitle")}</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={tW("roleName")}
            value={newRoleName}
            onChange={(e) => setNewRoleName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addNewRole();
              }
            }}
          />
          <SelectField
            label={tW("roleGroup")}
            value={newRoleGroupId}
            onChange={(e) => {
              const nextGroupId = e.target.value;
              setNewRoleGroupId(nextGroupId);
              const nextPg = operationalGroups.find((g) => String(g.id) === nextGroupId);
              const nextType = (nextPg && GROUP_NAME_TO_ROLE_TYPE[nextPg.name]) || "member";
              if (nextType !== "member") {
                setNewRoleSub("");
              }
            }}
          >
            {operationalGroups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </SelectField>

          {participatingDepts.length > 0 ? (
            <SelectField
              label={tW("roleTargetDept")}
              value={newRoleDept}
              onChange={(e) => {
                setNewRoleDept(e.target.value);
                setNewRoleSub("");
              }}
            >
              <option value="">{tW("roleWholeProjectScope")}</option>
              {participatingDepts.map((d) => (
                <option key={String(d.ref)} value={String(d.ref)}>
                  {d.name}
                </option>
              ))}
            </SelectField>
          ) : null}

          {isTech && isMemberNewRole && subsystemsForSelectedDept.length > 0 ? (
            <SelectField
              label={tW("roleTargetSubsystem")}
              value={newRoleSub}
              onChange={(e) => setNewRoleSub(e.target.value)}
            >
              <option value="">{tW("roleWholeDeptScope")}</option>
              {subsystemsForSelectedDept.map((s) => (
                <option key={s.ref} value={s.ref}>
                  {s.name}
                </option>
              ))}
            </SelectField>
          ) : null}
        </div>
        <label className="flex items-center gap-2 text-sm text-ink">
          <input type="checkbox" checked={newRoleCanPm} onChange={(e) => setNewRoleCanPm(e.target.checked)} />
          <span>{tW("roleCanPm")}</span>
        </label>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={!newRoleName.trim() || !newRoleGroupId}
          onClick={addNewRole}
        >
          <Plus className="size-4" aria-hidden="true" />
          {tW("addRole")}
        </Button>
      </div>

      {/* 3. Active Project Roles Summary List */}
      <div className="space-y-2 border-t border-line pt-4">
        <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wider text-muted uppercase">
          <Shield className="size-3.5 text-racing" aria-hidden="true" />
          {tW("activeProjectRolesTitle", {
            count: String(rolesStep.selected_roles.length + rolesStep.new_roles.length),
          })}
        </h3>
        {rolesStep.selected_roles.length === 0 && rolesStep.new_roles.length === 0 ? (
          <p className="text-sm text-muted">{tW("noRolesAddedYet")}</p>
        ) : (
          <ul className="space-y-1.5 text-sm">
            {rolesStep.selected_roles.map((sr, idx) => {
              const r = roleById.get(sr.role_id);
              const deptName = sr.org_unit_ref != null ? deptNameByRef.get(String(sr.org_unit_ref)) : null;
              const subName = sr.subsystem_ref ? subNameByRef.get(sr.subsystem_ref) : null;
              return (
                <li
                  key={`sel-${sr.role_id}-${idx}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-canvas/50 px-3 py-2"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-ink">{r?.name ?? `#${sr.role_id}`}</span>
                    <Badge tone="neutral">{tW("existingBadge")}</Badge>
                    {r ? <Badge tone="info">{r.role_type}</Badge> : null}
                    {deptName ? <Badge tone="neutral">{deptName}</Badge> : null}
                    {subName ? <Badge tone="strong">{subName}</Badge> : null}
                  </div>
                  <button
                    type="button"
                    className="inline-flex items-center gap-1 text-xs font-medium text-racing hover:underline"
                    onClick={() =>
                      onChange({
                        ...rolesStep,
                        selected_roles: rolesStep.selected_roles.filter((_, i) => i !== idx),
                      })
                    }
                  >
                    <Trash2 className="size-3.5" aria-hidden="true" />
                    {tW("removeItem")}
                  </button>
                </li>
              );
            })}

            {rolesStep.new_roles.map((nr) => {
              const deptName = nr.org_unit_ref != null ? deptNameByRef.get(String(nr.org_unit_ref)) : null;
              const subName = nr.subsystem_ref ? subNameByRef.get(nr.subsystem_ref) : null;
              const lockedLead = isNewTechProgram && isTeamBoardLeadRoleSpec(nr);
              const isOptMgr = isNewTechProgram && isTeamBoardManagerRoleSpec(nr);
              return (
                <li
                  key={nr.temp_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-navy/30 bg-surface px-3 py-2"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-ink">{nr.name}</span>
                    {lockedLead ? (
                      <Badge tone="strong">{tW("mandatoryPmRoleBadge")}</Badge>
                    ) : isOptMgr ? (
                      <Badge tone="neutral">{tW("optionalRoleBadge")}</Badge>
                    ) : (
                      <Badge tone="strong">{tW("newBadge")}</Badge>
                    )}
                    <Badge tone="info">{nr.role_type}</Badge>
                    {deptName ? <Badge tone="neutral">{deptName}</Badge> : null}
                    {subName ? <Badge tone="strong">{subName}</Badge> : null}
                  </div>
                  {lockedLead ? (
                    <span className="inline-flex items-center gap-1 text-xs text-muted">
                      <Lock className="size-3" aria-hidden="true" />
                      {tW("teamBoardAutomaticBadge")}
                    </span>
                  ) : (
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 text-xs font-medium text-racing hover:underline"
                      onClick={() =>
                        onChange({
                          ...rolesStep,
                          new_roles: rolesStep.new_roles.filter((x) => x.temp_id !== nr.temp_id),
                        })
                      }
                    >
                      <Trash2 className="size-3.5" aria-hidden="true" />
                      {tW("removeItem")}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Unused t reference guard */}
      <span className="sr-only">{t("newUnit")}</span>
    </div>
  );
}
