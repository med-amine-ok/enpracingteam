"use client";

import {
  Building2,
  Calculator,
  CircleAlert,
  ClipboardCheck,
  FlaskConical,
  Megaphone,
  PackageCheck,
  UsersRound,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Card } from "@/components/ui/card";
import { KpiCard } from "@/components/ui/kpi-card";
import { SelectField } from "@/components/ui/select-field";
import { useOrgUnits } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { AuditTimeline } from "./audit-timeline";
import { useDepartmentScoringDashboard, useScoringConfig, useScoringDashboard } from "./queries";
import {
  PanelPlaceholder,
  QueryFailure,
  RunStatusBadge,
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
import { ValidationIssueList } from "./validation-issues";

/** The Ranking Admin Dashboard (guide §5.3): completeness, the latest run, publication, issues, recent activity. */
export function ScoringDashboardPage() {
  return (
    <ScoringGate>
      <Dashboard />
    </ScoringGate>
  );
}

function Dashboard() {
  const t = useTranslations("Scoring");
  const when = useWhen();
  const decimal = useDecimal();
  const [season, setSeason] = useState<number | null>(null);
  const [departmentId, setDepartmentId] = useState<number | null>(null);
  const dashboard = useScoringDashboard(season);
  const activeConfig = useScoringConfig();
  const units = useOrgUnits();
  const departments = useMemo(
    () =>
      (units.data ?? [])
        .filter(
          (u) =>
            u.type === "fs_department" || u.type === "technical_department" || u.type === "club_department",
        )
        .sort((a, b) => a.name.localeCompare(b.name)),
    [units.data],
  );
  const deptDashboard = useDepartmentScoringDashboard(departmentId, season);
  const data = dashboard.data;

  if (dashboard.isError) {
    return <QueryFailure error={dashboard.error} />;
  }
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <ScoringHeader current="dashboard" title={t("dashboard.title")} description={t("dashboard.intro")} />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-64">
          <SeasonSelect value={season} onChange={setSeason} />
        </div>
        {data ? (
          <p className="text-sm text-muted">
            <bdi>{data.season.label}</bdi> ·{" "}
            {data.season.scoring_cutoff_at
              ? t("dashboard.cutoff", { date: when.dateTime(data.season.scoring_cutoff_at) })
              : t("dashboard.noCutoff")}
          </p>
        ) : null}
      </div>
      {!data ? (
        <PanelPlaceholder lines={6} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard label={t("dashboard.deliverables")} value={data.deliverables} icon={<PackageCheck />} />
            <KpiCard label={t("dashboard.validated")} value={data.validated} icon={<ClipboardCheck />} />
            <KpiCard
              label={t("dashboard.qualityComplete")}
              value={data.quality_complete}
              hint={t("dashboard.ofValidated", { count: data.validated })}
              icon={<ClipboardCheck />}
              href="/scoring/data"
            />
            <KpiCard label={t("dashboard.departments")} value={data.departments} icon={<Building2 />} />
            <KpiCard
              label={t("dashboard.members")}
              value={data.members}
              hint={t("dashboard.membersHint")}
              icon={<UsersRound />}
            />
            <KpiCard
              label={t("dashboard.latestRun")}
              value={data.latest_run ? `#${data.latest_run.id}` : "—"}
              hint={
                data.latest_run ? (
                  <span className="flex flex-wrap items-center gap-1.5">
                    {when.dateTime(data.latest_run.completed_at ?? data.latest_run.triggered_at)} ·{" "}
                    <bdi>{data.latest_run.formula_version}</bdi>
                    <RunStatusBadge status={data.latest_run.status} />
                  </span>
                ) : (
                  t("dashboard.noRun")
                )
              }
              icon={<Calculator />}
              href={data.latest_run ? `/scoring/runs/${data.latest_run.id}` : "/scoring/runs"}
            />
            <KpiCard
              label={t("dashboard.publication")}
              value={data.published_run ? t("published") : t("notPublished")}
              hint={
                data.published_run
                  ? t("dashboard.publishedRun", {
                      id: data.published_run.id,
                      date: when.dateTime(data.published_run.published_at),
                    })
                  : undefined
              }
              icon={<Megaphone />}
              href={data.published_run ? `/scoring/runs/${data.published_run.id}` : undefined}
            />
            <KpiCard
              label={t("dashboard.issues")}
              value={data.issues.length}
              icon={<CircleAlert />}
              accent={data.issues.length ? undefined : "var(--color-success)"}
              href="/scoring/data"
            />
          </div>
          <div className="grid gap-6 lg:grid-cols-5">
            <div className="space-y-6 lg:col-span-3">
              <Card
                title={t("dashboard.issuesTitle")}
                description={t("dashboard.issuesIntro")}
                action={
                  <Link href="/scoring/data" className="text-sm text-navy hover:underline">
                    {t("dashboard.openData")}
                  </Link>
                }
              >
                <ValidationIssueList issues={data.issues} />
              </Card>
            </div>
            <div className="space-y-6 lg:col-span-2">
              <Card title={t("dashboard.formulaTitle")}>
                <p className="flex items-center gap-2 text-sm">
                  <FlaskConical className="size-4 text-muted" aria-hidden="true" />
                  {data.current_formula ? (
                    <bdi className="font-semibold text-ink">{data.current_formula}</bdi>
                  ) : (
                    <span className="text-muted">{t("dashboard.noFormula")}</span>
                  )}
                </p>
                {activeConfig.data ? (
                  <p className="mt-1.5 text-xs text-muted">
                    {t("dashboard.activeConfigHint", {
                      early: decimal(activeConfig.data.tf_early, 2),
                      onTime: decimal(activeConfig.data.tf_on_time, 2),
                      cap: decimal(activeConfig.data.revision_cap, 2),
                    })}
                  </p>
                ) : null}
                <Link href="/scoring/formulas" className="mt-2 inline-block text-sm text-navy hover:underline">
                  {t("dashboard.openFormulas")}
                </Link>
              </Card>
              <Card
                title={t("dashboard.recentTitle")}
                action={
                  <Link href="/scoring/audit" className="text-sm text-navy hover:underline">
                    {t("dashboard.openAudit")}
                  </Link>
                }
              >
                <AuditTimeline entries={data.recent} compact />
              </Card>
            </div>
          </div>
          {departments.length > 0 ? (
            <Card
              title={t("dashboard.departmentLeaderboard")}
              description={t("dashboard.departmentLeaderboardIntro")}
            >
              <div className="mb-4 w-64">
                <SelectField
                  label={t("department")}
                  value={departmentId ?? ""}
                  onChange={(event) => setDepartmentId(event.target.value ? Number(event.target.value) : null)}
                >
                  <option value="">{t("dashboard.selectDepartment")}</option>
                  {departments.map((dept) => (
                    <option key={dept.id} value={dept.id}>
                      {dept.name}
                    </option>
                  ))}
                </SelectField>
              </div>
              {departmentId && deptDashboard.isError ? (
                <QueryFailure error={deptDashboard.error} />
              ) : departmentId && !deptDashboard.data ? (
                <PanelPlaceholder lines={3} />
              ) : departmentId && deptDashboard.data ? (
                <div className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-3">
                    <KpiCard
                      label={t("dashboard.departmentTotal")}
                      value={decimal(deptDashboard.data.total_points, 3)}
                    />
                    <KpiCard
                      label={t("dashboard.departmentDeliverables")}
                      value={deptDashboard.data.deliverables_scored}
                    />
                    <KpiCard label={t("dashboard.departmentMembers")} value={deptDashboard.data.member_count} />
                  </div>
                  {deptDashboard.data.members.length === 0 ? (
                    <p className="text-sm text-muted">{t("dashboard.departmentEmpty")}</p>
                  ) : (
                    <TableFrame minWidth="32rem">
                      <thead>
                        <tr className="border-b border-line">
                          <th className={th}>{t("rankings.rank")}</th>
                          <th className={th}>{t("rankings.member")}</th>
                          <th className={thEnd}>{t("rankings.deliverables")}</th>
                          <th className={thEnd}>{t("rankings.total")}</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-line">
                        {deptDashboard.data.members.map((row) => (
                          <tr key={row.member_id} data-testid="dept-ranking-row">
                            <td className={td}>#{row.rank}</td>
                            <td className={td}>
                              <Link
                                href={`/scoring/members/${row.member_id}`}
                                className="font-medium text-navy hover:underline"
                              >
                                <bdi>{row.name}</bdi>
                              </Link>
                            </td>
                            <td className={tdEnd}>{row.deliverables}</td>
                            <td className={tdEnd}>{decimal(row.total, 3)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </TableFrame>
                  )}
                </div>
              ) : null}
            </Card>
          ) : null}
        </>
      )}
    </div>
  );
}
