"use client";

import { Lock } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { SelectField } from "@/components/ui/select-field";
import type { BudgetPlanSeasonRow } from "./api";

/** Which season's plan is on the page, and whether it can still change. */
export function SeasonBar({
  seasons,
  season,
  onSeason,
  action,
}: {
  seasons: BudgetPlanSeasonRow[];
  /** The season on the page. */
  season?: number;
  onSeason: (season: number) => void;
  action?: ReactNode;
}) {
  const t = useTranslations("FinancePlan");
  const shown = seasons.find(({ id }) => id === season);
  return (
    <div className="flex flex-wrap items-end gap-x-4 gap-y-3">
      <div className="w-full sm:w-64">
        <SelectField
          label={t("season.label")}
          value={season ?? ""}
          onChange={(event) => onSeason(Number(event.target.value))}
        >
          {seasons.map((row) => (
            <option key={row.id} value={row.id}>
              {row.is_current ? t("season.current", { season: row.label }) : row.label}
            </option>
          ))}
        </SelectField>
      </div>
      {shown?.is_past ? (
        <Badge tone="neutral" className="mb-2.5 shrink whitespace-normal">
          <Lock className="size-3.5" aria-hidden="true" />
          {t("season.readOnly")}
        </Badge>
      ) : null}
      {action ? <div className="sm:ms-auto">{action}</div> : null}
    </div>
  );
}
