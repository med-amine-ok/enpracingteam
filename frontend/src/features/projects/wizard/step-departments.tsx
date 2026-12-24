"use client";

import { GitBranch, Lock, Plus, Shield, Trash2, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/text-field";
import type { WizardBootstrap } from "../wizard-api";
import { isTeamBoardDepartmentSpec } from "./wizard-state";
import {
  nextTempId,
  type BasicsState,
  type ChildDepartmentsState,
  type FlatOrgNode,
  type OrgStructureState,
} from "./wizard-types";

type StepDepartmentsProps = {
  basics: BasicsState;
  orgStep: OrgStructureState;
  childDeptsStep: ChildDepartmentsState;
  bootstrap: WizardBootstrap;
  flatUnits: FlatOrgNode[];
  onChange: (next: ChildDepartmentsState) => void;
};

export function StepDepartments({
  basics,
  orgStep,
  childDeptsStep,
  bootstrap,
  flatUnits,
  onChange,
}: StepDepartmentsProps) {
  const tW = useTranslations("Projects.wizard");
  const [newDeptName, setNewDeptName] = useState("");
  const [newDeptShort, setNewDeptShort] = useState("");

  const isNewOrg = orgStep.mode === "new";
  const owningExisting =
    !isNewOrg && orgStep.existing_org_unit_id != null
      ? flatUnits.find((u) => u.id === orgStep.existing_org_unit_id)
      : undefined;

  const existingChildDepts =
    !isNewOrg && owningExisting
      ? flatUnits.filter((u) => u.type === "technical_department" && u.parent === owningExisting.id)
      : [];

  const parentProgram =
    basics.hierarchy_role === "part" && basics.parent_project_id != null
      ? bootstrap.technical_programs.find((p) => p.id === basics.parent_project_id)
      : undefined;
  const parentProgramDeptIds = new Set(
    (parentProgram?.department_ids ?? []).filter((id) => existingChildDepts.some((d) => d.id === id)),
  );

  const subCountByDept = new Map<number, number>();
  for (const s of bootstrap.existing_subsystems ?? []) {
    subCountByDept.set(s.org_unit_id, (subCountByDept.get(s.org_unit_id) ?? 0) + 1);
  }

  function addNewDepartment() {
    const cleaned = newDeptName.trim();
    if (!cleaned) return;
    const tid = nextTempId(
      "tmp-org-dept-",
      childDeptsStep.new_departments.map((d) => d.temp_id),
    );
    onChange({
      existing_org_unit_ids: isNewOrg ? [] : childDeptsStep.existing_org_unit_ids,
      new_departments: [
        ...childDeptsStep.new_departments,
        {
          temp_id: tid,
          name: cleaned,
          ...(newDeptShort.trim() ? { short_name: newDeptShort.trim() } : {}),
        },
      ],
    });
    setNewDeptName("");
    setNewDeptShort("");
  }

  const teamBoardDepts = childDeptsStep.new_departments.filter((d) => isTeamBoardDepartmentSpec(d));
  const customNewDepts = childDeptsStep.new_departments.filter((d) => !isTeamBoardDepartmentSpec(d));
  const leadRoleName = bootstrap.program_team_board_defaults?.team_lead_role.name || "Team Lead";
  const managerRoleName = bootstrap.program_team_board_defaults?.team_manager_role.name || "Team Manager";

  return (
    <div className="space-y-5">
      {basics.hierarchy_role === "program" && teamBoardDepts.length > 0 ? (
        <div className="space-y-2 rounded-lg border border-navy/30 bg-navy/5 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Shield className="size-4 text-racing" aria-hidden="true" />
              <span className="text-sm font-semibold text-navy">{teamBoardDepts[0].name}</span>
              {teamBoardDepts[0].short_name ? (
                <span className="text-xs text-muted">({teamBoardDepts[0].short_name})</span>
              ) : null}
              <Badge tone="strong">
                <Lock className="me-1 inline size-3" aria-hidden="true" />
                {tW("teamBoardAutomaticBadge")}
              </Badge>
            </div>
          </div>
          <p className="text-xs text-muted">
            {tW("teamBoardAutoCreatedDesc", {
              board: teamBoardDepts[0].name,
              lead: leadRoleName,
              manager: managerRoleName,
            })}
          </p>
        </div>
      ) : null}

      {isNewOrg ? (
        <Alert tone="info">
          {tW("newOrgDepartmentsHint", {
            team: orgStep.new_org_unit.name.trim() || tW("newUnitFallback"),
          })}
        </Alert>
      ) : existingChildDepts.length > 0 ? (
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-semibold tracking-wider text-muted uppercase">
              {tW("existingChildDeptsForTeam", { team: owningExisting?.name ?? "" })}
            </p>
            <div className="flex flex-wrap gap-2">
              {parentProgramDeptIds.size > 0 ? (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    onChange({
                      ...childDeptsStep,
                      existing_org_unit_ids: Array.from(
                        new Set([...childDeptsStep.existing_org_unit_ids, ...parentProgramDeptIds]),
                      ),
                    })
                  }
                >
                  <GitBranch className="size-3.5" aria-hidden="true" />
                  {tW("useParentProgramDepts")}
                </Button>
              ) : null}
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() =>
                  onChange({
                    ...childDeptsStep,
                    existing_org_unit_ids: existingChildDepts.map((d) => d.id),
                  })
                }
              >
                {tW("selectAll")}
              </Button>
              {childDeptsStep.existing_org_unit_ids.length > 0 ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    onChange({
                      ...childDeptsStep,
                      existing_org_unit_ids: [],
                    })
                  }
                >
                  {tW("clearSelection")}
                </Button>
              ) : null}
            </div>
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2">
            {existingChildDepts.map((dept) => {
              const checked = childDeptsStep.existing_org_unit_ids.includes(dept.id);
              const subCount = subCountByDept.get(dept.id) ?? 0;
              return (
                <label
                  key={dept.id}
                  className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm transition-colors ${
                    checked ? "border-navy bg-navy/5" : "border-line bg-canvas/50 hover:border-navy/50"
                  }`}
                >
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={checked}
                    onChange={() =>
                      onChange({
                        ...childDeptsStep,
                        existing_org_unit_ids: checked
                          ? childDeptsStep.existing_org_unit_ids.filter((id) => id !== dept.id)
                          : [...childDeptsStep.existing_org_unit_ids, dept.id],
                      })
                    }
                  />
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink">{dept.name}</span>
                      <Badge tone="neutral">{tW("existingBadge")}</Badge>
                      {parentProgramDeptIds.has(dept.id) ? (
                        <Badge tone="info">{tW("fromParentProgramBadge")}</Badge>
                      ) : null}
                    </div>
                    <p className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-muted">
                      <span className="inline-flex items-center gap-1">
                        <Users className="size-3" aria-hidden="true" />
                        {tW("deptMembersCount", { count: String(dept.member_count) })}
                      </span>
                      {subCount > 0 ? <span>{tW("deptSubsystemsCount", { count: String(subCount) })}</span> : null}
                      {dept.head_member ? (
                        <span>
                          {tW("deptHeadLabel", {
                            name: `${dept.head_member.first_name} ${dept.head_member.last_name}`,
                          })}
                        </span>
                      ) : null}
                    </p>
                  </div>
                </label>
              );
            })}
          </div>
        </div>
      ) : (
        <Alert tone="info">{tW("noExistingChildDepts")}</Alert>
      )}

      {/* Add New Child Technical Departments (both existing-team and new-team modes) */}
      <div className="space-y-3 border-t border-line pt-4">
        <p className="text-xs font-semibold tracking-wider text-muted uppercase">{tW("addNewDepartmentsTitle")}</p>
        <div className="grid gap-2.5 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <TextField
              label={tW("newDeptName")}
              value={newDeptName}
              onChange={(e) => setNewDeptName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  addNewDepartment();
                }
              }}
            />
          </div>
          <TextField
            label={tW("newUnitShortName")}
            value={newDeptShort}
            onChange={(e) => setNewDeptShort(e.target.value)}
          />
        </div>
        <Button type="button" variant="secondary" size="sm" onClick={addNewDepartment}>
          <Plus className="size-4" aria-hidden="true" />
          {tW("addChildDept")}
        </Button>

        {customNewDepts.length > 0 ? (
          <ul className="space-y-2 pt-1">
            {customNewDepts.map((d) => (
              <li
                key={d.temp_id}
                className="flex items-center justify-between gap-2 rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
              >
                <div className="flex items-center gap-2">
                  <span className="font-medium text-ink">{d.name}</span>
                  {d.short_name ? <span className="text-xs text-muted">({d.short_name})</span> : null}
                  <Badge tone="info">{tW("newBadge")}</Badge>
                </div>
                <button
                  type="button"
                  className="inline-flex items-center gap-1 text-xs font-medium text-racing hover:underline"
                  onClick={() =>
                    onChange({
                      ...childDeptsStep,
                      new_departments: childDeptsStep.new_departments.filter((x) => x.temp_id !== d.temp_id),
                    })
                  }
                >
                  <Trash2 className="size-3.5" aria-hidden="true" />
                  {tW("removeItem")}
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </div>
  );
}
