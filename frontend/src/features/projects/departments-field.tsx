"use client";

import { useTranslations } from "next-intl";
import type { OrgUnit } from "@/features/members/api";

const DEPARTMENT_TYPES = new Set([
  "fs_department",
  "club_department",
  "club_pole",
  "fs_team",
  "technical_team",
  "technical_department",
]);

/** The units that may take part in a project: the departments and poles of the club and of the FS team. */
export function departmentChoices(units: OrgUnit[], ownerId?: number | null) {
  return units
    .filter((unit) => unit.is_active !== false && DEPARTMENT_TYPES.has(unit.type) && unit.id !== ownerId)
    .sort((a, b) => a.name.localeCompare(b.name));
}

/** The departments taking part in a project: their heads create and lead its tasks. */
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
      <legend className="mb-1.5 text-xs font-semibold tracking-widest text-muted uppercase">
        {t("departmentsLabel")}
      </legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {units.map((unit) => (
          <label
            key={unit.id}
            className="flex items-center gap-2 rounded-lg border border-line px-3 py-2.5 text-sm text-ink has-[:checked]:border-racing"
          >
            <input
              type="checkbox"
              checked={value.includes(unit.id)}
              onChange={(event) =>
                onChange(event.target.checked ? [...value, unit.id] : value.filter((id) => id !== unit.id))
              }
            />
            <span className="min-w-0 flex-1 truncate">{unit.name}</span>
          </label>
        ))}
      </div>
      <p className="text-xs text-muted">{t("departmentsHint")}</p>
    </fieldset>
  );
}
