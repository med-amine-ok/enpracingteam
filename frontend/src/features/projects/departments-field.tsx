"use client";

import { useTranslations } from "next-intl";
import type { OrgUnit } from "@/features/members/api";

const DEPARTMENT_TYPES = new Set(["club_department", "club_pole", "technical_team", "technical_department"]);

/** The units that may take part in a project: club departments/poles and technical teams/departments. */
export function departmentChoices(units: OrgUnit[], ownerId?: number | null) {
  return units
    .filter((unit) => unit.is_active !== false && DEPARTMENT_TYPES.has(unit.type) && unit.id !== ownerId)
    .sort((a, b) => a.name.localeCompare(b.name));
}

/**
 * The departments of a technical project's own Program (`programUnitId`), and those already chosen, so that a
 * department from elsewhere can still be removed.
 */
export function programDepartmentChoices(units: OrgUnit[], programUnitId: number, chosen: number[]) {
  const parents = new Map(units.map((unit) => [unit.id, unit.parent]));
  const inProgram = (id: number) => {
    const seen = new Set<number>();
    for (let up = parents.get(id); up != null && !seen.has(up); up = parents.get(up)) {
      if (up === programUnitId) return true;
      seen.add(up);
    }
    return false;
  };
  return departmentChoices(units, programUnitId).filter((unit) => inProgram(unit.id) || chosen.includes(unit.id));
}

/** The departments taking part in a project: their heads create and lead its work orders. */
export function DepartmentsField({
  units,
  value,
  onChange,
}: {
  units: OrgUnit[];
  value: number[];
  onChange: (value: number[]) => void;
}) {
  const t = useTranslations("Projects");
  return (
    <fieldset className="space-y-2">
      <legend className="mb-1.5 text-sm font-semibold text-ink">{t("departmentsLabel")}</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {units.map((unit) => (
          <label
            key={unit.id}
            className="flex cursor-pointer items-center gap-2.5 rounded-md border border-line bg-surface px-3 py-2.5 text-sm text-ink transition-colors hover:border-navy/50 has-[:checked]:border-navy has-[:checked]:bg-navy/5"
          >
            <input
              type="checkbox"
              className="size-4 shrink-0 accent-navy"
              checked={value.includes(unit.id)}
              onChange={(event) =>
                onChange(event.target.checked ? [...value, unit.id] : value.filter((id) => id !== unit.id))
              }
            />
            <span className="min-w-0 flex-1 truncate">{unit.name}</span>
          </label>
        ))}
      </div>
      <p className="text-xs text-muted">{t(units.length > 0 ? "departmentsHint" : "departmentsNone")}</p>
    </fieldset>
  );
}
