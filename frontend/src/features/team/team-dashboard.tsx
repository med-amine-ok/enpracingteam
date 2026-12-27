"use client";

import { FileBarChart, TriangleAlert, UserCheck } from "lucide-react";
import { useFormatter, useNow, useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { UnitMark } from "@/components/ui/unit-mark";
import { useOrgUnits, useUnitLivery } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  INDICATORS,
  type Colour,
  type Dashboard,
  type DepartmentRow,
  type IndicatorKey,
  type MemberHealth,
} from "./api";
import { useDashboard, useReportingRights } from "./queries";
import { ColourBadge, MemberHealthBadge, useWarningText } from "./team-parts";

/** The three lights of the general state, in this order; the one that is lit says the same as the word above. */
const LIGHTS: [Colour, string][] = [
  ["green", "bg-green shadow-[0_0_10px_rgb(5_150_105/0.7)]"],
  ["orange", "bg-amber shadow-[0_0_10px_rgb(217_119_6/0.7)]"],
  ["red", "bg-racing shadow-[0_0_10px_rgb(190_30_45/0.8)]"],
];
/** The number of active members stands under the general state; the eight others share the rest of the block. */
const OTHERS = INDICATORS.filter((key) => key !== "active_members");

/**
 * The Team Manager's dashboard (Team Manager – ERP Requirements §1, §5, §7): the indicators in green,
 * orange or red, the early warnings, the departments and the members. A leader sees their departments.
 */
export function TeamDashboard() {
  const t = useTranslations("Team");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const rights = useReportingRights();
  const dashboard = useDashboard(!!rights.data?.dashboard);

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.team")} title={t("title")} description={t("intro")}>
        {rights.data?.reports ? (
          <Link href="/team/reports" className={buttonClassName("secondary")}>
            <FileBarChart className="size-4" aria-hidden="true" />
            {t("reportsLink")}
          </Link>
        ) : null}
      </PageHeader>
      {rights.data && !rights.data.dashboard ? (
        <Alert tone="info">{t("forbidden")}</Alert>
      ) : dashboard.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(dashboard.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => dashboard.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !dashboard.data ? (
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      ) : (
        <DashboardContent data={dashboard.data} />
      )}
    </PageShell>
  );
}

function DashboardContent({ data }: { data: Dashboard }) {
  return (
    <>
      <Figures data={data} />
      <div className="grid items-start gap-5 xl:grid-cols-2">
        <Warnings data={data} />
        <Members data={data} />
      </div>
      <Departments data={data} />
    </>
  );
}

/** The general state as a start light, then the figures it comes from. */
function Figures({ data }: { data: Dashboard }) {
  const t = useTranslations("Team");
  const value = useIndicatorValue(data);
  return (
    <div className="grid overflow-hidden rounded-lg border border-line bg-surface shadow-card lg:grid-cols-[minmax(0,1fr)_minmax(0,3.4fr)]">
      <div className="flex flex-col justify-between gap-5 bg-navy p-5 text-white max-lg:sm:flex-row max-lg:sm:items-end">
        <div className="space-y-3.5">
          <p className="space-y-2">
            <span className="block text-sm font-semibold text-steel">{t("overall")}</span>
            <span className="heading block text-3xl leading-none font-extrabold rtl:leading-tight">
              {t(`colour.${data.overall}`)}
            </span>
          </p>
          <span className="flex gap-1.5" aria-hidden="true">
            {LIGHTS.map(([colour, lit]) => (
              <span
                key={colour}
                className={cn("h-3.5 w-11 -skew-x-[18deg]", colour === data.overall ? lit : "bg-white/15")}
              />
            ))}
          </span>
          {data.scope === "department" ? <p className="text-sm text-steel">{t("departmentScope")}</p> : null}
        </div>
        <div role="group" aria-label={t("indicator.active_members")}>
          <p className="text-sm text-steel">{t("indicator.active_members")}</p>
          <p className="font-display text-3xl leading-tight font-bold tabular-nums">{value("active_members")}</p>
        </div>
      </div>
      <section
        aria-label={t("indicatorsTitle")}
        className="grid grid-cols-2 gap-px bg-line max-lg:border-t max-lg:border-line md:grid-cols-4"
      >
        {OTHERS.map((name) => {
          const { status } = data.indicators[name];
          return (
            <div
              key={name}
              role="group"
              aria-label={t(`indicator.${name}`)}
              className="flex flex-col justify-between gap-2 bg-surface p-4"
            >
              <p className="text-sm leading-snug text-muted">{t(`indicator.${name}`)}</p>
              <div className="flex min-h-15 flex-col items-start gap-2">
                <p
                  dir="ltr"
                  className={cn(
                    "font-display text-3xl leading-none font-bold whitespace-nowrap tabular-nums",
                    status === "red" ? "text-racing" : "text-navy",
                  )}
                >
                  {value(name)}
                </p>
                {status !== "neutral" ? <ColourBadge colour={status} /> : null}
              </div>
            </div>
          );
        })}
      </section>
    </div>
  );
}

function useIndicatorValue(data: Dashboard) {
  const format = useFormatter();
  return (name: IndicatorKey) => {
    const indicator = data.indicators[name];
    if (indicator.value === null) {
      return "—";
    }
    if (name.endsWith("_rate")) {
      return `${format.number(indicator.value, { maximumFractionDigits: 1, numberingSystem: "latn" })} %`;
    }
    return indicator.total !== null ? `${indicator.value} / ${indicator.total}` : String(indicator.value);
  };
}

function Warnings({ data }: { data: Dashboard }) {
  const t = useTranslations("Team");
  const text = useWarningText();
  return (
    <Card flush title={t("warningsTitle", { count: data.warnings.length, shown: String(data.warnings.length) })}>
      {data.warnings.length === 0 ? (
        <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noWarnings")}</p>
      ) : (
        <ul className="divide-y divide-line">
          {data.warnings.map((row, index) => (
            <li
              key={`${row.kind}-${index}`}
              className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1.5 px-4 py-3 sm:px-5"
            >
              <span className="flex min-w-0 flex-1 basis-56 items-start gap-3 text-sm text-ink">
                <TriangleAlert
                  className={cn("mt-0.5 size-4 shrink-0", row.severity === "red" ? "text-racing" : "text-amber")}
                  aria-hidden="true"
                />
                {row.deliverable ? (
                  <Link
                    href={`/work/deliverables/${row.deliverable.id}`}
                    className="min-w-0 break-words underline-offset-2 hover:text-racing hover:underline"
                  >
                    {text(row)}
                  </Link>
                ) : (
                  <span className="min-w-0 break-words">{text(row)}</span>
                )}
              </span>
              <ColourBadge colour={row.severity} />
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function Departments({ data }: { data: Dashboard }) {
  const t = useTranslations("Team");
  const format = useFormatter();
  const units = useOrgUnits();
  const liveryOf = useUnitLivery();
  if (data.departments.length === 0) {
    return null;
  }
  // The dashboard gives a unit's id, not its code: without the list of the units, no mark is shown.
  const codes = new Map(units.data?.map((unit) => [unit.id, unit.code]));
  const count = (key: "members" | "validated" | "in_progress" | "overdue" | "priority" | "blockers") => ({
    key,
    header: t(`column.${key}`),
    numeric: true,
    cell: (row: DepartmentRow) => (
      <span
        className={cn(
          row[key] === 0 ? "text-muted" : key === "overdue" || key === "blockers" ? "text-racing" : "text-navy",
        )}
      >
        {row[key]}
      </span>
    ),
  });
  const columns: Column<DepartmentRow>[] = [
    {
      key: "unit",
      header: t("department"),
      className: "font-semibold text-ink",
      cell: (row) => {
        const code = codes.get(row.unit.id);
        return code ? (
          <UnitMark color={liveryOf(code, row.unit.type).color}>{row.unit.name}</UnitMark>
        ) : (
          <bdi>{row.unit.name}</bdi>
        );
      },
    },
    count("members"),
    count("validated"),
    count("in_progress"),
    count("overdue"),
    count("priority"),
    count("blockers"),
    {
      key: "attendance",
      header: t("column.attendance"),
      numeric: true,
      className: "text-navy",
      cell: (row) =>
        row.attendance_rate === null ? (
          "—"
        ) : (
          <span dir="ltr" className="whitespace-nowrap">
            {`${format.number(row.attendance_rate, { maximumFractionDigits: 1, numberingSystem: "latn" })} %`}
          </span>
        ),
    },
    { key: "status", header: t("column.status"), cell: (row) => <ColourBadge colour={row.status} /> },
  ];
  return (
    <Card flush title={t("departmentsTitle")}>
      <DataTable
        label={t("departmentsTitle")}
        columns={columns}
        rows={data.departments}
        rowKey={(row) => row.unit.id}
        className="rounded-none border-0 shadow-none"
      />
    </Card>
  );
}

function Members({ data }: { data: Dashboard }) {
  const t = useTranslations("Team");
  const format = useFormatter();
  const now = useNow({ updateInterval: 60_000 });
  const [filter, setFilter] = useState<"all" | "attention">("attention");
  const rows = data.members.filter((row) => filter === "all" || row.status !== "active" || row.overdue > 0);
  const order: Record<MemberHealth, number> = { inactive: 0, at_risk: 1, active: 2 };
  const sorted = [...rows].sort((a, b) => order[a.status] - order[b.status]);
  return (
    <Card
      flush
      title={t("membersTitle", { count: data.members.length, shown: String(data.members.length) })}
      action={
        <Segmented
          label={t("membersShown")}
          value={filter}
          onChange={setFilter}
          options={[
            { value: "attention", label: t("toFollow") },
            { value: "all", label: t("everyone") },
          ]}
        />
      }
    >
      {sorted.length === 0 ? (
        <p className="flex items-center gap-3 px-4 py-4 text-sm text-ink sm:px-5">
          <UserCheck className="size-5 text-muted" aria-hidden="true" />
          {t("nobodyToFollow")}
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {sorted.map((row) => (
            <li key={row.member.id} className="flex items-center gap-3 px-4 py-3 sm:px-5">
              <Avatar firstName={row.member.first_name} lastName={row.member.last_name} seed={row.member.id} />
              <div className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-4 gap-y-1.5">
                <div className="min-w-0 flex-1 basis-52 space-y-0.5 text-xs text-muted">
                  <Link
                    href={`/members/${row.member.id}`}
                    className="block text-sm font-semibold break-words text-navy hover:text-racing"
                  >
                    <bdi>
                      {row.member.first_name} {row.member.last_name}
                    </bdi>
                  </Link>
                  <p>
                    {row.units.length > 0 ? (
                      <>
                        <bdi>{row.units.join(", ")}</bdi>
                        {" · "}
                      </>
                    ) : null}
                    {row.last_activity
                      ? t("lastActivity", { when: format.relativeTime(new Date(row.last_activity), now) })
                      : t("noActivity")}
                  </p>
                  <p>{t("openWork", { open: String(row.open_deliverables), overdue: String(row.overdue) })}</p>
                </div>
                <MemberHealthBadge status={row.status} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
