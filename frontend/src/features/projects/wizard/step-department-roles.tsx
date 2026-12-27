"use client";

import { Lock, Plus, Sparkles, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { RoleType } from "@/features/members/api";
import { cn } from "@/lib/utils";
import type { WizardBootstrap } from "../wizard-api";
import { usePendingInput } from "./pending-input";
import {
  headRoleOf,
  isTeamBoardLeadRoleSpec,
  isTeamBoardManagerRoleSpec,
  rolesOfDepartment,
  startingRolesForDepartment,
  type ParticipatingDeptOption,
} from "./wizard-state";
import { nextTempId, type NewRoleSpec, type RolesState } from "./wizard-types";

/** The permission group behind each type of role. */
const TYPE_TO_GROUP_NAME: Record<RoleType, string> = {
  head_of_department: "Department Heads",
  member: "Members",
  admin: "Admins",
};
const ROLE_TYPES: RoleType[] = ["member", "head_of_department", "admin"];

type StepDepartmentRolesProps = {
  rolesStep: RolesState;
  bootstrap: WizardBootstrap;
  isPart: boolean;
  participatingDepts: ParticipatingDeptOption[];
  onChange: (next: RolesState) => void;
  /** Puts back the optional Team Manager of a Program. */
  onAddTeamManager: () => void;
};

/**
 * The roles of a technical project, department by department: those of existing departments come as they are, and new
 * ones can be added. A role belongs to a department, never to a subsystem, and a department has one head role.
 */
export function StepDepartmentRoles({
  rolesStep,
  bootstrap,
  isPart,
  participatingDepts,
  onChange,
  onAddTeamManager,
}: StepDepartmentRolesProps) {
  const tW = useTranslations("Projects.wizard");
  const tMem = useTranslations("Member");
  const canCreate = bootstrap.rights.can_create_roles;
  const newRolesOf = (dept: ParticipatingDeptOption) =>
    rolesStep.new_roles.filter((r) => String(r.org_unit_ref) === String(dept.ref));
  const add = (roles: NewRoleSpec[]) => onChange({ ...rolesStep, new_roles: [...rolesStep.new_roles, ...roles] });

  if (participatingDepts.length === 0) {
    return <Alert tone="info">{tW("partNeedsDepartments")}</Alert>;
  }

  return (
    <div className="space-y-6">
      <p className="text-sm text-muted">{tW("departmentRolesIntro")}</p>
      <div className="space-y-3">
        {participatingDepts.map((d) => {
          const existing = typeof d.ref === "number" ? rolesOfDepartment(d.ref, bootstrap) : [];
          const created = newRolesOf(d);
          // The head and member roles the department still misses. A Team Board has no head: its Team Lead leads it.
          const starting =
            canCreate && !(d.is_new && d.is_team_board)
              ? startingRolesForDepartment({ ref: d.ref, name: d.name }, rolesStep.new_roles, bootstrap).filter(
                  (role) =>
                    !existing.some((r) => r.role_type === role.role_type) &&
                    !(d.is_team_board && role.role_type === "head_of_department"),
                )
              : [];
          return (
            <section key={String(d.ref)} aria-label={d.name} className="rounded-lg border border-line bg-canvas/40 p-3">
              <h3 className="flex flex-wrap items-center gap-2 text-sm font-semibold text-navy">
                {d.name}
                {d.is_new ? <Badge tone="info">{tW("newBadge")}</Badge> : null}
              </h3>
              {existing.length + created.length === 0 ? (
                <p className="mt-2 text-sm text-muted">{tW("deptWithoutRoles")}</p>
              ) : (
                <ul className="mt-2 divide-y divide-line">
                  {existing.map((r) => (
                    <li key={r.id} className="flex flex-wrap items-center gap-2 py-1.5 text-sm">
                      <span className="text-ink">{r.name}</span>
                      <Badge tone="neutral">{tMem(`roleTypes.${r.role_type}`)}</Badge>
                      {r.role_type !== "member" ? <Fixed label={tW("fixedRole")} /> : null}
                    </li>
                  ))}
                  {created.map((r) => (
                    <li key={r.temp_id} className="flex flex-wrap items-center gap-2 py-1.5 text-sm">
                      <span className="text-ink">{r.name}</span>
                      <Badge tone="neutral">{tMem(`roleTypes.${r.role_type}`)}</Badge>
                      {isTeamBoardLeadRoleSpec(r) ? (
                        <Fixed label={tW("mandatoryPmRoleBadge")} />
                      ) : (
                        <>
                          {isTeamBoardManagerRoleSpec(r) ? (
                            <Badge tone="neutral">{tW("optionalRoleBadge")}</Badge>
                          ) : null}
                          <button
                            type="button"
                            aria-label={tW("removeNamed", { name: r.name })}
                            className="ms-auto inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-racing-strong hover:underline"
                            onClick={() =>
                              onChange({
                                ...rolesStep,
                                new_roles: rolesStep.new_roles.filter((x) => x.temp_id !== r.temp_id),
                              })
                            }
                          >
                            <Trash2 className="size-3.5" aria-hidden="true" />
                            {tW("removeItem")}
                          </button>
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              {d.is_new && d.is_team_board && !created.some(isTeamBoardManagerRoleSpec) ? (
                <Button type="button" variant="ghost" size="sm" className="mt-2" onClick={onAddTeamManager}>
                  <Plus className="size-4" aria-hidden="true" />
                  {tW("addNamedRole", {
                    role: bootstrap.program_team_board_defaults?.team_manager_role.name || "Team Manager",
                  })}
                </Button>
              ) : null}
              {starting.length > 0 ? (
                <Button type="button" variant="ghost" size="sm" className="mt-2" onClick={() => add(starting)}>
                  <Sparkles className="size-4" aria-hidden="true" />
                  {starting.length > 1
                    ? tW("addStartingRoles", { first: starting[0].name, second: starting[1].name })
                    : tW("addNamedRole", { role: starting[0].name })}
                </Button>
              ) : null}
            </section>
          );
        })}
      </div>

      {canCreate ? (
        <NewRoleForm
          rolesStep={rolesStep}
          bootstrap={bootstrap}
          isPart={isPart}
          participatingDepts={participatingDepts}
          onAdd={(role) => add([role])}
        />
      ) : null}
    </div>
  );
}

function Fixed({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center gap-1 text-xs text-muted">
      <Lock className="size-3" aria-hidden="true" />
      {label}
    </span>
  );
}

function NewRoleForm({
  rolesStep,
  bootstrap,
  isPart,
  participatingDepts,
  onAdd,
}: {
  rolesStep: RolesState;
  bootstrap: WizardBootstrap;
  isPart: boolean;
  participatingDepts: ParticipatingDeptOption[];
  onAdd: (role: NewRoleSpec) => void;
}) {
  const tW = useTranslations("Projects.wizard");
  const tMem = useTranslations("Member");
  const radioName = useId();
  const [name, setName] = useState("");
  const [deptRef, setDeptRef] = useState("");
  const [type, setType] = useState<RoleType>("member");
  usePendingInput(name);

  const dept = participatingDepts.find((d) => String(d.ref) === deptRef);
  const headRole = dept ? headRoleOf(dept, rolesStep.new_roles, bootstrap) : null;
  /** Why a type cannot be chosen in this department. */
  function refusal(roleType: RoleType): string | null {
    if (!dept) return null;
    if (roleType === "head_of_department") {
      if (dept.is_team_board) return tW("teamBoardHasNoHead");
      if (headRole) return tW(dept.is_new ? "headRoleExists" : "headRoleFixed", { role: headRole });
    }
    if (roleType === "admin" && isPart && !dept.is_new) return tW("adminsFixedInPart");
    return null;
  }

  const wanted = name.trim();
  const nameTaken =
    wanted !== "" &&
    [
      ...(dept && typeof dept.ref === "number" ? rolesOfDepartment(dept.ref, bootstrap) : []),
      ...rolesStep.new_roles,
    ].some((r) => r.name.trim().toLowerCase() === wanted.toLowerCase());
  const group = bootstrap.permission_groups.find((g) => g.name === TYPE_TO_GROUP_NAME[type]);
  const ready = Boolean(wanted && dept && group && !nameTaken && !refusal(type));

  function submit() {
    if (!ready || !dept || !group) return;
    onAdd({
      temp_id: nextTempId(
        "tmp-role-",
        rolesStep.new_roles.map((r) => r.temp_id),
      ),
      name: wanted,
      role_type: type,
      permission_group_id: group.id,
      org_unit_ref: dept.ref,
      subsystem_ref: null,
      can_be_project_manager: false,
      is_leadership: type !== "member",
      is_project_specific: true,
    });
    setName("");
    setType("member");
  }

  return (
    <div className="space-y-4 border-t border-line pt-4">
      <h3 className="text-sm font-semibold text-ink">{tW("createScopedRoleTitle")}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={tW("roleTitle")}
          value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              submit();
            }
          }}
        />
        <SelectField label={tW("subsystemDept")} value={deptRef} onChange={(e) => setDeptRef(e.target.value)}>
          <option value="">{tW("chooseDeptOption")}</option>
          {participatingDepts.map((d) => (
            <option key={String(d.ref)} value={String(d.ref)}>
              {d.name}
            </option>
          ))}
        </SelectField>
      </div>
      {nameTaken ? (
        <p className="text-xs font-semibold text-racing-strong">{tW("roleNameTaken", { name: wanted })}</p>
      ) : null}
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium text-ink">{tW("roleTypeQuestion")}</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {ROLE_TYPES.map((roleType) => {
            const reason = refusal(roleType);
            const on = type === roleType && !reason;
            return (
              <label
                key={roleType}
                className={cn(
                  "flex items-start gap-2 rounded-lg border p-3 text-sm transition-colors",
                  on ? "border-navy bg-navy/5" : "border-line bg-surface",
                  reason ? "cursor-not-allowed opacity-70" : "cursor-pointer hover:border-navy",
                )}
              >
                <input
                  type="radio"
                  className="mt-0.5 size-4 shrink-0 accent-navy"
                  name={radioName}
                  checked={on}
                  disabled={Boolean(reason)}
                  onChange={() => setType(roleType)}
                />
                <span className="space-y-0.5">
                  <span className="block font-medium text-ink">{tMem(`roleTypes.${roleType}`)}</span>
                  <span className="block text-xs text-muted">{reason ?? tW(`roleTypeHelp.${roleType}`)}</span>
                </span>
              </label>
            );
          })}
        </div>
      </fieldset>
      <Button type="button" variant="secondary" size="sm" disabled={!ready} onClick={submit}>
        <Plus className="size-4" aria-hidden="true" />
        {tW("addRole")}
      </Button>
    </div>
  );
}
