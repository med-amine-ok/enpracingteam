"use client";

import { Clock } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { useOrgUnits } from "@/features/members/use-members";
import { useWorkMe } from "@/features/workflow/queries";
import { Link } from "@/i18n/navigation";
import type { TimeInput } from "./api";
import { useTimeInputs } from "./queries";
import {
  PanelPlaceholder,
  QueryFailure,
  ScoringGate,
  ScoringHeader,
  SeasonSelect,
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
  const [chosenSeason, setChosenSeason] = useState<number | null>(null);
  const [department, setDepartment] = useState<number | null>(null);
  const season = chosenSeason ?? me.data?.current_season?.id ?? null;

  const departments = useMemo(
    () =>
      (units.data ?? [])
        .filter((u) => u.type === "technical_department" || u.type === "club_department")
        .sort((a, b) => a.name.localeCompare(b.name)),
    [units.data],
  );

  const timeInputs = useTimeInputs({ season, department });

  if (timeInputs.isError) {
    return <QueryFailure error={timeInputs.error} />;
  }

  return (
    <PageShell>
      <ScoringHeader current="timeInputs" title={t("timeInputs.title")} description={t("timeInputs.intro")} />
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-full sm:w-60">
          <SeasonSelect value={chosenSeason} onChange={setChosenSeason} />
        </div>
        {departments.length > 0 ? (
          <div className="w-full sm:w-60">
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
      {!timeInputs.data ? <PanelPlaceholder lines={5} /> : <TimeInputsTable rows={timeInputs.data} />}
    </PageShell>
  );
}

function TimeInputsTable({ rows }: { rows: TimeInput[] }) {
  const t = useTranslations("Scoring");
  const decimal = useDecimal();
  const when = useWhen();
  const columns: Column<TimeInput>[] = [
    {
      key: "deliverable",
      header: t("timeInputs.deliverable"),
      cell: (row) => (
        <span className="min-w-0">
          <Link
            href={`/work/deliverables/${row.deliverable}`}
            className="font-semibold break-words text-navy hover:text-racing"
          >
            <bdi>
              {row.deliverable_code ? `${row.deliverable_code} — ${row.deliverable_title}` : row.deliverable_title}
            </bdi>
          </Link>
          <span className="mt-0.5 block text-xs text-muted">
            <bdi>{row.department_name}</bdi>
            {row.snapshot != null ? <> · {t("timeInputs.snapshotLinked", { id: row.snapshot })}</> : null}
          </span>
        </span>
      ),
    },
    {
      key: "original",
      header: t("timeInputs.originalDeadline"),
      className: "@3xl:whitespace-nowrap",
      cell: (row) => when.date(row.original_deadline),
    },
    {
      key: "relief",
      header: t("timeInputs.reliefDays"),
      numeric: true,
      cell: (row) => row.total_relief_days ?? 0,
    },
    {
      key: "effective",
      header: t("timeInputs.effectiveDeadline"),
      className: "@3xl:whitespace-nowrap",
      cell: (row) => when.date(row.effective_deadline),
    },
    {
      key: "submission",
      header: t("timeInputs.firstSubmission"),
      cell: (row) => when.dateTime(row.first_submission_at),
    },
    {
      key: "ratio",
      header: t("timeInputs.delayRatio"),
      numeric: true,
      cell: (row) => decimal(row.delay_ratio, 4),
    },
    {
      key: "factor",
      header: t("timeInputs.timeFactor"),
      numeric: true,
      cell: (row) =>
        row.time_factor != null ? (
          <Badge tone={Number(row.time_factor) >= 1 ? "success" : "warning"}>{decimal(row.time_factor, 3)}</Badge>
        ) : (
          "—"
        ),
    },
    {
      key: "formula",
      header: t("timeInputs.formulaVersion"),
      cell: (row) => <bdi>{row.formula_version ?? "—"}</bdi>,
    },
  ];
  if (rows.length === 0) {
    return <EmptyState icon={<Clock />} title={t("timeInputs.empty")} />;
  }
  return (
    <DataTable
      label={t("timeInputs.title")}
      columns={columns}
      rows={rows}
      rowKey={(row) => row.id}
      rowProps={() => ({ "data-testid": "time-input-row" })}
    />
  );
}
