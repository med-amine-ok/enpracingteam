"use client";

import { ClipboardList, GitBranch, TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { StatStrip } from "@/components/ui/stat-strip";
import { Link } from "@/i18n/navigation";
import {
  DELIVERABLE_STATUSES,
  WORK_ORDER_STATUSES,
  type DepartmentProgress,
  type OperationalReport,
  type SeasonOverview,
} from "../api";
import { DeliverableStatusBadge, ProgressMeter, WorkOrderStatusBadge } from "../badges";
import { useOperationalReport, useSeasonOverview, useSeasons, useWorkMe } from "../queries";
import { DepartmentName, WorkOrderRow, codeAndTitle } from "../rows";
import { WorkflowHeader } from "../workflow-header";
import { Empty, useDates } from "./parts";
import { WorkloadList } from "./work-dashboard";

/**
 * Operational progress (front guide §12.1): Season → Project → Department → Work Order, as the backend aggregates
 * them. Nothing is recomputed here, and nothing of the scoring is shown.
 */
export function ReportsPage() {
  const t = useTranslations("WorkHub");
  const seasons = useSeasons();
  const workMe = useWorkMe();
  const [chosen, setChosen] = useState<number | null>(null);
  const season = chosen ?? workMe.data?.current_season?.id ?? seasons.data?.[0]?.id ?? null;
  const overview = useSeasonOverview(season);
  const report = useOperationalReport(season ? { season } : {});

  return (
    <PageShell>
      <WorkflowHeader current="reports" description={t("reports.intro")}>
        <div className="w-60">
          <SelectField
            label={t("reports.season")}
            value={season ?? ""}
            onChange={(event) => setChosen(Number(event.target.value) || null)}
          >
            {(seasons.data ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </SelectField>
        </div>
      </WorkflowHeader>
      {seasons.isError ? <LoadError error={seasons.error} /> : null}
      {season ? (
        overview.isError ? (
          <LoadError error={overview.error} />
        ) : !overview.data ? (
          <LinesPlaceholder lines={4} />
        ) : (
          <SeasonPart overview={overview.data} />
        )
      ) : seasons.data ? (
        <Empty>{t("reports.noSeason")}</Empty>
      ) : null}
      {report.isError ? (
        <LoadError error={report.error} />
      ) : !report.data ? (
        <LinesPlaceholder lines={6} />
      ) : (
        <ReportPart report={report.data} />
      )}
      <Rules />
    </PageShell>
  );
}

/** How the backend aggregates progress (spec §6). */
function Rules() {
  const t = useTranslations("WorkHub");
  return (
    <Card title={t("reports.rulesTitle")} description={t("reports.rulesIntro")}>
      <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
        {(["workOrder", "department", "project", "season"] as const).map((level) => (
          <div key={level} className="space-y-0.5">
            <dt className="font-semibold text-navy">{t(`reports.rules.${level}.title`)}</dt>
            <dd className="text-muted">{t(`reports.rules.${level}.text`)}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

function SeasonPart({ overview }: { overview: SeasonOverview }) {
  const t = useTranslations("WorkHub");
  const tWorkflow = useTranslations("Workflow");
  return (
    <Card
      title={t("reports.seasonProgress", { season: overview.season.label })}
      action={<ProgressMeter value={overview.progress} label={tWorkflow("progress")} className="w-48" />}
    >
      {overview.projects.length === 0 ? (
        <Empty>{t("reports.noProjects")}</Empty>
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {overview.projects.map((project) => (
            <li key={project.id} className="space-y-3 rounded-md border border-line p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
                <Link
                  href={`/work/projects/${project.id}`}
                  dir="auto"
                  className="font-display text-base leading-tight font-bold tracking-wide text-navy uppercase hover:text-racing"
                >
                  {project.name}
                </Link>
                <ProgressMeter value={project.progress} label={tWorkflow("progress")} className="w-40" />
              </div>
              <DepartmentRows rows={project.departments} />
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export function DepartmentRows<T extends DepartmentProgress>({
  rows,
  extra,
}: {
  rows: T[];
  extra?: (row: T) => ReactNode;
}) {
  const t = useTranslations("WorkHub");
  const tWorkflow = useTranslations("Workflow");
  if (rows.length === 0) {
    return <Empty>{t("reports.noDepartments")}</Empty>;
  }
  return (
    <ul className="space-y-2.5">
      {rows.map((row) => (
        <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <span className="flex min-w-0 flex-wrap items-center gap-x-3 text-ink">
            <DepartmentName id={row.id} name={row.name} />
            {extra ? <span className="text-xs text-muted">{extra(row)}</span> : null}
          </span>
          <ProgressMeter value={row.progress} label={`${tWorkflow("progress")} · ${row.name}`} className="w-40" />
        </li>
      ))}
    </ul>
  );
}

function ReportPart({ report }: { report: OperationalReport }) {
  const t = useTranslations("WorkHub");
  const tWorkflow = useTranslations("Workflow");
  const { day } = useDates();
  return (
    <div className="space-y-5">
      <StatStrip
        label={t("reports.figures")}
        stats={[
          {
            key: "orders",
            label: t("reports.workOrders"),
            value: Object.values(report.work_orders_by_status).reduce((sum, value) => sum + (value ?? 0), 0),
            icon: <ClipboardList />,
          },
          {
            key: "overdue",
            label: t("reports.overdue"),
            value: report.overdue.length,
            icon: <TriangleAlert />,
            tone: report.overdue.length > 0 ? "danger" : "neutral",
          },
          {
            key: "waiting",
            label: t("reports.waiting"),
            value: report.waiting,
            hint: t("reports.waitingHint"),
            icon: <GitBranch />,
          },
        ]}
      />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title={t("reports.byStatus")}>
          <div className="space-y-4">
            <div className="space-y-2">
              <p className="eyebrow">{tWorkflow("tabs.workOrders")}</p>
              <ul className="flex flex-wrap gap-2">
                {WORK_ORDER_STATUSES.filter((status) => report.work_orders_by_status[status]).map((status) => (
                  <li key={status} className="inline-flex items-center gap-1.5">
                    <WorkOrderStatusBadge status={status} />
                    <span className="text-sm font-semibold text-ink tabular-nums">
                      {report.work_orders_by_status[status]}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="space-y-2">
              <p className="eyebrow">{tWorkflow("tabs.deliverables")}</p>
              <ul className="flex flex-wrap gap-2">
                {DELIVERABLE_STATUSES.filter((status) => report.deliverables_by_status[status]).map((status) => (
                  <li key={status} className="inline-flex items-center gap-1.5">
                    <DeliverableStatusBadge status={status} />
                    <span className="text-sm font-semibold text-ink tabular-nums">
                      {report.deliverables_by_status[status]}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Card>
        <Card title={t("reports.departments")}>
          <DepartmentRows
            rows={report.departments}
            extra={(row) => t("reports.workOrderCount", { count: row.work_orders })}
          />
        </Card>
      </div>
      <Card flush title={t("reports.workOrderProgress")}>
        {report.work_orders.length === 0 ? (
          <Empty inset>{t("reports.noWorkOrders")}</Empty>
        ) : (
          <ul className="divide-y divide-line">
            {report.work_orders.map((order) => (
              <WorkOrderRow key={order.id} order={order} department={{ name: order.department }}>
                {"budget_tier" in order && order.budget_tier != null ? (
                  <Badge tone="neutral">{t("reports.budget", { tier: order.budget_tier })}</Badge>
                ) : null}
              </WorkOrderRow>
            ))}
          </ul>
        )}
      </Card>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card flush title={t("reports.overdueList")}>
          {report.overdue.length === 0 ? (
            <Empty inset>{t("reports.noOverdue")}</Empty>
          ) : (
            <ul className="divide-y divide-line">
              {report.overdue.map((item) => (
                <li
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2.5 text-sm sm:px-5"
                >
                  <Link
                    href={`/work/deliverables/${item.id}`}
                    dir="auto"
                    className="font-medium text-navy hover:text-racing"
                  >
                    {codeAndTitle(item)}
                  </Link>
                  <span className="text-xs font-semibold text-racing-strong">
                    {day(item.effective_deadline ?? item.original_deadline)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card flush title={t("reports.workload")}>
          <div className="p-4 sm:p-5">
            <WorkloadList rows={report.workload} />
          </div>
        </Card>
      </div>
    </div>
  );
}
