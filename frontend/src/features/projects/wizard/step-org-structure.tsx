"use client";

import { Building2, Lock } from "lucide-react";
import { useTranslations } from "next-intl";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { WizardBootstrap } from "../wizard-api";
import type { BasicsState, FlatOrgNode, OrgStructureState } from "./wizard-types";

type StepOrgStructureProps = {
  isTech: boolean;
  basics: BasicsState;
  orgStep: OrgStructureState;
  bootstrap: WizardBootstrap;
  flatUnits: FlatOrgNode[];
  onChange: (next: OrgStructureState) => void;
};

export function StepOrgStructure({ isTech, basics, orgStep, bootstrap, flatUnits, onChange }: StepOrgStructureProps) {
  const t = useTranslations("Projects");
  const tW = useTranslations("Projects.wizard");

  const clubUnits = flatUnits.filter((u) => u.type === "club_department" || u.type === "club_pole");
  const { rights } = bootstrap;
  // A unit's leader creates projects for the units they lead, not for the others.
  const owningUnits = rights.can_create_units ? clubUnits : clubUnits.filter((u) => rights.unit_ids.includes(u.id));
  const clubDepartments = flatUnits.filter((u) => u.type === "club_department");
  const projectDept = flatUnits.find((u) => u.id === bootstrap.defaults.project_department_id);

  // Technical Part is strictly locked to its parent Program's owning technical team.
  const isLockedPart = isTech && basics.hierarchy_role === "part";
  // Technical Program always creates a new technical_team under Project Department (no "Use existing org unit" option).
  const isTechProgram = isTech && basics.hierarchy_role === "program";
  const effectiveMode: "existing" | "new" = isTechProgram ? "new" : orgStep.mode;
  const parentProgram = isLockedPart
    ? bootstrap.technical_programs.find((p) => p.id === basics.parent_project_id)
    : undefined;
  const inheritedUnit = parentProgram ? flatUnits.find((u) => u.id === parentProgram.org_unit_id) : undefined;

  if (isLockedPart) {
    return (
      <div className="space-y-4">
        <Alert tone="info">
          <div className="flex items-start gap-2.5">
            <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <div className="space-y-1 text-sm">
              <p className="font-semibold">{tW("orgLockedForPartTitle")}</p>
              <p className="text-xs opacity-90">
                {parentProgram
                  ? tW("orgLockedForPartDesc", {
                      program: parentProgram.name,
                      team: inheritedUnit?.name ?? parentProgram.org_unit__name,
                    })
                  : tW("orgLockedForPartMissingParent")}
              </p>
            </div>
          </div>
        </Alert>
        {parentProgram ? (
          <div className="flex items-center gap-3 rounded-lg border border-line bg-canvas/60 px-4 py-3">
            <Building2 className="size-5 text-navy" aria-hidden="true" />
            <div>
              <p className="text-sm font-semibold text-ink">{inheritedUnit?.name ?? parentProgram.org_unit__name}</p>
              <p className="text-xs text-muted">{tW("orgModeExisting")}</p>
            </div>
            <Badge tone="strong" className="ms-auto">
              {tW("inheritedBadge")}
            </Badge>
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {!isTechProgram && rights.can_create_units ? (
        <div className="flex flex-wrap gap-3">
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-canvas/60 px-3.5 py-2 text-sm hover:border-navy">
            <input
              type="radio"
              name="org_mode"
              checked={effectiveMode === "existing"}
              onChange={() =>
                onChange({
                  ...orgStep,
                  mode: "existing",
                })
              }
            />
            <span className="font-medium text-ink">{tW("orgModeExisting")}</span>
          </label>
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-canvas/60 px-3.5 py-2 text-sm hover:border-navy">
            <input
              type="radio"
              name="org_mode"
              checked={effectiveMode === "new"}
              onChange={() =>
                onChange({
                  ...orgStep,
                  mode: "new",
                  existing_org_unit_id: null,
                  new_org_unit: {
                    ...orgStep.new_org_unit,
                    temp_id: orgStep.new_org_unit.temp_id || "tmp-org-1",
                    type: isTech ? "technical_team" : "club_pole",
                    parent_id: orgStep.new_org_unit.parent_id ?? bootstrap.defaults.project_department_id,
                  },
                })
              }
            />
            <span className="font-medium text-ink">{isTech ? tW("orgModeNew") : tW("orgModeNewClub")}</span>
          </label>
        </div>
      ) : null}

      {effectiveMode === "existing" ? (
        <div className="space-y-4">
          <SelectField
            label={t("newUnit")}
            required
            value={orgStep.existing_org_unit_id != null ? String(orgStep.existing_org_unit_id) : ""}
            onChange={(e) =>
              onChange({
                ...orgStep,
                existing_org_unit_id: e.target.value ? Number(e.target.value) : null,
              })
            }
          >
            <option value="">{t("newChooseUnit")}</option>
            {owningUnits.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </SelectField>
        </div>
      ) : (
        <div className="space-y-4 rounded-lg border border-line bg-canvas/40 p-4">
          {isTechProgram ? <p className="text-sm font-semibold text-ink">{tW("orgModeNew")}</p> : null}
          <p className="text-xs text-muted">
            {isTech
              ? tW("newTechTeamParentInfo", { parent: projectDept?.name ?? "Project Department" })
              : tW("newClubPoleParentInfo")}
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField
              label={tW("newUnitName")}
              required
              value={orgStep.new_org_unit.name}
              onChange={(e) =>
                onChange({
                  ...orgStep,
                  mode: "new",
                  existing_org_unit_id: null,
                  new_org_unit: {
                    ...orgStep.new_org_unit,
                    temp_id: orgStep.new_org_unit.temp_id || "tmp-org-1",
                    type: isTech ? "technical_team" : "club_pole",
                    parent_id: isTech
                      ? bootstrap.defaults.project_department_id
                      : (orgStep.new_org_unit.parent_id ?? bootstrap.defaults.project_department_id),
                    name: e.target.value,
                  },
                })
              }
            />
            <TextField
              label={tW("newUnitShortName")}
              value={orgStep.new_org_unit.short_name}
              onChange={(e) =>
                onChange({
                  ...orgStep,
                  mode: "new",
                  existing_org_unit_id: null,
                  new_org_unit: {
                    ...orgStep.new_org_unit,
                    short_name: e.target.value,
                  },
                })
              }
            />
            {!isTech ? (
              <div className="sm:col-span-2">
                <SelectField
                  label={tW("newClubPoleParentLabel")}
                  required
                  value={orgStep.new_org_unit.parent_id != null ? String(orgStep.new_org_unit.parent_id) : ""}
                  onChange={(e) =>
                    onChange({
                      ...orgStep,
                      new_org_unit: {
                        ...orgStep.new_org_unit,
                        parent_id: e.target.value ? Number(e.target.value) : null,
                      },
                    })
                  }
                >
                  <option value="">{t("newChooseUnit")}</option>
                  {clubDepartments.map((dept) => (
                    <option key={dept.id} value={dept.id}>
                      {dept.name}
                    </option>
                  ))}
                </SelectField>
              </div>
            ) : null}
          </div>
        </div>
      )}

      {/* Optional additional participating club departments for cross-department Club projects */}
      {!isTech && clubUnits.length > 0 ? (
        <div className="space-y-2 border-t border-line pt-4">
          <p className="text-xs font-semibold tracking-wider text-muted uppercase">{tW("additionalClubDepts")}</p>
          <div className="flex flex-wrap gap-2">
            {clubUnits
              .filter((u) => u.id !== orgStep.existing_org_unit_id)
              .map((u) => {
                const checked = orgStep.participating_org_unit_ids.includes(u.id);
                return (
                  <label
                    key={u.id}
                    className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm hover:border-navy"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        onChange({
                          ...orgStep,
                          participating_org_unit_ids: checked
                            ? orgStep.participating_org_unit_ids.filter((id) => id !== u.id)
                            : [...orgStep.participating_org_unit_ids, u.id],
                        })
                      }
                    />
                    <span>{u.name}</span>
                  </label>
                );
              })}
          </div>
        </div>
      ) : null}
    </div>
  );
}
