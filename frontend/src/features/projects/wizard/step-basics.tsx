"use client";

import { GitBranch, Link2, Lock } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId } from "react";
import { Badge } from "@/components/ui/badge";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { WizardBootstrap } from "../wizard-api";
import type { BasicsState } from "./wizard-types";

type StepBasicsProps = {
  isTech: boolean;
  basics: BasicsState;
  bootstrap: WizardBootstrap;
  onChange: (next: BasicsState) => void;
};

export function StepBasics({ isTech, basics, bootstrap, onChange }: StepBasicsProps) {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
  const tW = useTranslations("Projects.wizard");

  const descriptionId = useId();

  const technicalPrograms = bootstrap.technical_programs;
  const technicalProjects = bootstrap.technical_projects ?? [];
  const isPart = isTech && basics.hierarchy_role === "part";
  const parentProgram = technicalPrograms.find((p) => p.id === basics.parent_project_id);
  const programSeason = bootstrap.seasons.find((s) => s.id === parentProgram?.season_id);

  return (
    <div className="space-y-5">
      {/* Locked Project Type Banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-canvas/70 px-4 py-3">
        <div className="flex items-center gap-2 text-sm">
          <Lock className="size-4 text-muted" aria-hidden="true" />
          <span className="font-medium text-ink">{t("newType")}:</span>
          <Badge tone={isTech ? "strong" : "neutral"}>
            {isTech ? tWork("projectType.technical") : tWork("projectType.club")}
          </Badge>
        </div>
        <p className="text-xs text-muted">{isTech ? tW("lockedTypeTechnicalHint") : tW("lockedTypeClubHint")}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <TextField
            label={t("newName")}
            required
            value={basics.name}
            onChange={(e) => onChange({ ...basics, name: e.target.value })}
          />
        </div>

        {/* Club workflow: NO hierarchy field; instead show "Related to" Technical Project */}
        {!isTech ? (
          <div className="sm:col-span-2">
            <SelectField
              label={tW("relatedToLabel")}
              value={basics.related_technical_project_id != null ? String(basics.related_technical_project_id) : ""}
              onChange={(e) =>
                onChange({
                  ...basics,
                  related_technical_project_id: e.target.value ? Number(e.target.value) : null,
                })
              }
            >
              <option value="">{tW("relatedToNone")}</option>
              {technicalProjects.map((tp) => {
                const indent = tp.hierarchy_role === "part" ? "↳ " : "";
                const roleLabel = tWork(`hierarchyRole.${tp.hierarchy_role}`);
                return (
                  <option key={tp.id} value={tp.id}>
                    {indent}
                    {tp.name} ({roleLabel})
                  </option>
                );
              })}
            </SelectField>
            <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
              <Link2 className="size-3.5" aria-hidden="true" />
              {tW("relatedToHint")}
            </p>
          </div>
        ) : (
          <>
            <SelectField
              label={t("newHierarchy")}
              value={basics.hierarchy_role ?? "program"}
              onChange={(e) => {
                const nextRole = e.target.value as "program" | "part";
                onChange({
                  ...basics,
                  hierarchy_role: nextRole,
                  parent_project_id: nextRole === "part" ? basics.parent_project_id : null,
                });
              }}
            >
              {bootstrap.rights.can_create_programs ? (
                <option value="program">{tWork("hierarchyRole.program")}</option>
              ) : null}
              <option value="part">{tWork("hierarchyRole.part")}</option>
            </SelectField>

            {isPart ? (
              <TextField
                label={tW("seasonLabel")}
                readOnly
                value={programSeason?.label ?? ""}
                placeholder={tW("seasonFromProgram")}
              />
            ) : (
              <SelectField
                label={tW("seasonLabel")}
                value={basics.season_id != null ? String(basics.season_id) : ""}
                onChange={(e) =>
                  onChange({
                    ...basics,
                    season_id: e.target.value ? Number(e.target.value) : null,
                  })
                }
              >
                <option value="">{tW("chooseSeason")}</option>
                {bootstrap.seasons.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </SelectField>
            )}

            {basics.hierarchy_role === "part" ? (
              <div className="sm:col-span-2">
                <SelectField
                  label={tW("parentProgramRequiredLabel")}
                  required
                  value={basics.parent_project_id != null ? String(basics.parent_project_id) : ""}
                  onChange={(e) =>
                    onChange({
                      ...basics,
                      parent_project_id: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                >
                  <option value="">{tW("chooseParentProgram")}</option>
                  {technicalPrograms.map((prog) => (
                    <option key={prog.id} value={prog.id}>
                      {prog.name} ({prog.org_unit__name})
                    </option>
                  ))}
                </SelectField>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
                  <GitBranch className="size-3.5" aria-hidden="true" />
                  {tW("parentProgramRequiredHint")}
                </p>
              </div>
            ) : null}
          </>
        )}

        {!isTech ? (
          <SelectField
            label={tW("seasonLabel")}
            value={basics.season_id != null ? String(basics.season_id) : ""}
            onChange={(e) =>
              onChange({
                ...basics,
                season_id: e.target.value ? Number(e.target.value) : null,
              })
            }
          >
            <option value="">{tW("chooseSeason")}</option>
            {bootstrap.seasons.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </SelectField>
        ) : null}

        <TextField
          label={tW("codeLabel")}
          valueDir="ltr"
          value={basics.code}
          onChange={(e) => onChange({ ...basics, code: e.target.value })}
        />
        <TextField
          label={t("keyLabel")}
          valueDir="ltr"
          maxLength={10}
          value={basics.key}
          onChange={(e) => onChange({ ...basics, key: e.target.value.toUpperCase() })}
        />
        <TextField
          label={t("newStart")}
          type="date"
          value={basics.start_date}
          onChange={(e) => onChange({ ...basics, start_date: e.target.value })}
        />
        <TextField
          label={t("newEnd")}
          type="date"
          value={basics.end_date}
          onChange={(e) => onChange({ ...basics, end_date: e.target.value })}
        />
        <div className="space-y-1.5 sm:col-span-2">
          <label htmlFor={descriptionId} className="block text-xs font-semibold tracking-widest text-muted uppercase">
            {t("newDescription")}
          </label>
          <textarea
            id={descriptionId}
            rows={3}
            value={basics.description}
            onChange={(e) => onChange({ ...basics, description: e.target.value })}
            className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink focus:border-navy focus:outline-none"
          />
        </div>
      </div>
    </div>
  );
}
