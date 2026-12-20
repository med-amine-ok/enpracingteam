"use client";

import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { SelectField } from "@/components/ui/select-field";
import { useOrgUnits } from "@/features/members/use-members";
import { useWorkMe } from "@/features/workflow/queries";
import { Link } from "@/i18n/navigation";
import { useTimeInputs } from "./queries";
import {
  PanelPlaceholder,
  QueryFailure,
  ScoringGate,
  ScoringHeader,
  SeasonSelect,
  TableFrame,
  td,
  tdEnd,
  th,
  thEnd,
  useDecimal,
  useWhen,
} from "./scoring-parts";

/** Read-only computed TimeInputs workspace (`/scoring/time-inputs`, Ranking Admins only). */
export function TimeInputsPage() {
  return (
    <ScoringGate>
      <TimeInputs />
    </ScoringGate>
  );
}

function TimeInputs() {
  const t = useTranslations("Scoring");
  const me = useWorkMe();
  const units = useOrgUnits();
  const decimal = useDecimal();
  const when = useWhen();
  const [chosenSeason, setChosenSeason] = useState<number | null>(null);
  const [department, setDepartment] = useState<number | null>(null);
  const season = chosenSeason ?? me.data?.current_season?.id ?? null;

  const departments = useMemo(
    () =>
      (units.data ?? [])
        .filter((u) => u.type === "fs_department" || u.type === "technical_department" || u.type === "club_department")
        .sort((a, b) => a.name.localeCompare(b.name)),
    [units.data],
  );

  const timeInputs = useTimeInputs({ season, department });

  if (timeInputs.isError) {
    return <QueryFailure error={timeInputs.error} />;
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <ScoringHeader current="timeInputs" title={t("timeInputs.title")} description={t("timeInputs.intro")} />
      <div className="flex flex-wrap items-end gap-4">
        <div className="w-60">
          <SeasonSelect value={chosenSeason} onChange={setChosenSeason} />
        </div>
        {departments.length > 0 ? (
          <div className="w-60">
            <SelectField
              label={t("department")}
              value={department ?? ""}
              onChange={(event) => setDepartment(event.target.value ? Number(event.target.value) : null)}
            >
              <option value="">{t("allDepartments")}</option>
              {departments.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                </option>
              ))}
            </SelectField>
          </div>
        ) : null}
      </div>
      {!timeInputs.data ? (
        <PanelPlaceholder lines={5} />
      ) : (
        <Card title={t("timeInputs.title")}>
          {timeInputs.data.length === 0 ? (
            <p className="text-sm text-muted">{t("timeInputs.empty")}</p>
          ) : (
            <TableFrame minWidth="64rem">
              <thead>
                <tr className="border-b border-line">
                  <th className={th}>{t("timeInputs.deliverable")}</th>
                  <th className={th}>{t("timeInputs.department")}</th>
                  <th className={th}>{t("timeInputs.originalDeadline")}</th>
                  <th className={th}>{t("timeInputs.effectiveDeadline")}</th>
                  <th className={thEnd}>{t("timeInputs.reliefDays")}</th>
                  <th className={th}>{t("timeInputs.firstSubmission")}</th>
                  <th className={thEnd}>{t("timeInputs.delayRatio")}</th>
                  <th className={thEnd}>{t("timeInputs.timeFactor")}</th>
                  <th className={th}>{t("timeInputs.formulaVersion")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {timeInputs.data.map((row) => (
                  <tr key={row.id} data-testid="time-input-row">
                    <td className={td}>
                      <Link
                        href={`/work/deliverables/${row.deliverable}`}
                        className="font-medium text-navy hover:underline"
                      >
                        <bdi>
                          {row.deliverable_code
                            ? `${row.deliverable_code} — ${row.deliverable_title}`
                            : row.deliverable_title}
                        </bdi>
                      </Link>
                      {row.snapshot != null ? (
                        <span className="mt-0.5 block text-xs text-muted">
                          {t("timeInputs.snapshotLinked", { id: row.snapshot })}
                        </span>
                      ) : null}
                    </td>
                    <td className={td}>
                      <bdi>{row.department_name}</bdi>
                    </td>
                    <td className={td}>{when.date(row.original_deadline)}</td>
                    <td className={td}>{when.date(row.effective_deadline)}</td>
                    <td className={tdEnd}>{row.total_relief_days ?? 0}</td>
                    <td className={td}>{when.dateTime(row.first_submission_at)}</td>
                    <td className={tdEnd}>{decimal(row.delay_ratio, 4)}</td>
                    <td className={tdEnd}>
                      {row.time_factor != null ? (
                        <Badge tone={Number(row.time_factor) >= 1 ? "success" : "warning"}>
                          {decimal(row.time_factor, 3)}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className={td}>
                      <bdi>{row.formula_version ?? "—"}</bdi>
                    </td>
                  </tr>
                ))}
              </tbody>
            </TableFrame>
          )}
        </Card>
      )}
    </div>
  );
}
