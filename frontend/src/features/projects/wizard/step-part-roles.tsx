"use client";

import { Lock, Plus, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { WizardBootstrap } from "../wizard-api";
import { usePendingInput } from "./pending-input";
import {
  GROUP_NAME_TO_ROLE_TYPE,
  departmentHasHead,
  rolesOfDepartment,
  type ParticipatingDeptOption,
} from "./wizard-state";
import { nextTempId, type RolesState } from "./wizard-types";

type StepPartRolesProps = {
  rolesStep: RolesState;
  bootstrap: WizardBootstrap;
  participatingDepts: ParticipatingDeptOption[];
  onChange: (next: RolesState) => void;
};

/**
 * The roles of a Part, department by department: those of its Program's departments come as they are, and new ones
 * can be added. A role belongs to a department, never to a subsystem.
 */
export function StepPartRoles({ rolesStep, bootstrap, participatingDepts, onChange }: StepPartRolesProps) {
  const tW = useTranslations("Projects.wizard");
  const tMem = useTranslations("Member");
  const [name, setName] = useState("");
  const [deptRef, setDeptRef] = useState("");
  const [groupId, setGroupId] = useState("");
  usePendingInput(name);

  const dept = participatingDepts.find((d) => String(d.ref) === deptRef);
  // The head and the admins of an existing department stay as they are, so only member roles can be added to it.
  const groups = bootstrap.permission_groups.filter(
    (g) =>
      g.category === "operational" &&
      (!dept || !departmentHasHead(dept, bootstrap) || GROUP_NAME_TO_ROLE_TYPE[g.name] === "member"),
  );
  const group = groups.find((g) => String(g.id) === groupId);
  const nameTaken = Boolean(
    dept &&
    name.trim() &&
    [
      ...(typeof dept.ref === "number" ? rolesOfDepartment(dept.ref, bootstrap) : []),
      ...rolesStep.new_roles.filter((r) => String(r.org_unit_ref) === deptRef),
    ].some((r) => r.name.trim().toLowerCase() === name.trim().toLowerCase()),
  );
  const ready = Boolean(name.trim() && dept && group && !nameTaken);

  function addRole() {
    if (!ready || !dept || !group) return;
    const role_type = GROUP_NAME_TO_ROLE_TYPE[group.name] ?? "member";
    onChange({
      ...rolesStep,
      new_roles: [
        ...rolesStep.new_roles,
        {
          temp_id: nextTempId(
            "tmp-role-",
            rolesStep.new_roles.map((r) => r.temp_id),
          ),
          name: name.trim(),
          role_type,
          permission_group_id: group.id,
          org_unit_ref: dept.ref,
          subsystem_ref: null,
          can_be_project_manager: group.name === "Project Managers",
          is_leadership: role_type !== "member",
          is_project_specific: true,
        },
      ],
    });
    setName("");
  }

  if (participatingDepts.length === 0) {
    return <Alert tone="info">{tW("partNeedsDepartments")}</Alert>;
  }

  return (
    <div className="space-y-6">
      <p className="text-sm text-muted">{tW("partRolesIntro")}</p>
      <div className="space-y-3">
        {participatingDepts.map((d) => {
          const existing = typeof d.ref === "number" ? rolesOfDepartment(d.ref, bootstrap) : [];
          const created = rolesStep.new_roles.filter((r) => String(r.org_unit_ref) === String(d.ref));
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
                      {r.role_type !== "member" ? (
                        <span className="inline-flex items-center gap-1 text-xs text-muted">
                          <Lock className="size-3" aria-hidden="true" />
                          {tW("fixedRole")}
                        </span>
                      ) : null}
                    </li>
                  ))}
                  {created.map((r) => (
                    <li key={r.temp_id} className="flex flex-wrap items-center gap-2 py-1.5 text-sm">
                      <span className="text-ink">{r.name}</span>
                      <Badge tone="neutral">{tMem(`roleTypes.${r.role_type}`)}</Badge>
                      <Badge tone="info">{tW("newBadge")}</Badge>
                      <button
                        type="button"
                        aria-label={tW("removeNamed", { name: r.name })}
                        className="ms-auto inline-flex items-center gap-1 text-xs font-medium text-racing hover:underline"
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
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>

      {bootstrap.rights.can_create_roles ? (
        <div className="space-y-3 border-t border-line pt-4">
          <h3 className="text-xs font-semibold tracking-wider text-muted uppercase">{tW("createScopedRoleTitle")}</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <TextField
              label={tW("roleName")}
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  addRole();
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
            <SelectField
              label={tW("roleGroup")}
              value={group ? groupId : ""}
              onChange={(e) => setGroupId(e.target.value)}
            >
              <option value="">{tW("chooseGroupOption")}</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name} ({tMem(`roleTypes.${GROUP_NAME_TO_ROLE_TYPE[g.name] ?? "member"}`)})
                </option>
              ))}
            </SelectField>
          </div>
          {nameTaken ? <p className="text-xs text-racing">{tW("roleNameTaken", { name: name.trim() })}</p> : null}
          <Button type="button" variant="secondary" size="sm" disabled={!ready} onClick={addRole}>
            <Plus className="size-4" aria-hidden="true" />
            {tW("addRole")}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
