"use client";

import { ArrowRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState, type ReactNode } from "react";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { StatStrip } from "@/components/ui/stat-strip";
import { useOrgUnits } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import type { DepartmentScoringDashboard, ScoringDashboard } from "./api";
import { AuditTimeline } from "./audit-timeline";
import { useDepartmentScoringDashboard, useScoringConfig, useScoringDashboard } from "./queries";
import {
  NothingHere,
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
        .filter((u) => u.type === "technical_department" || u.type === "club_department")
        .sort((a, b) => a.name.localeCompare(b.name)),
    [units.data],
  );
  const deptDashboard = useDepartmentScoringDashboard(departmentId, season);
  const data = dashboard.data;

  if (dashboard.isError) {
    return <QueryFailure error={dashboard.error} />;
  }
  return (
    <PageShell>
      <ScoringHeader current="dashboard" title={t("dashboard.title")} description={t("dashboard.intro")} />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-full sm:w-64">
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
          <Steps data={data} />
          <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            <div className="space-y-5">
              <Card
                flush
                title={t("dashboard.issuesTitle")}
                description={t("dashboard.issuesIntro")}
                action={<CardLink href="/scoring/data">{t("dashboard.openData")}</CardLink>}
              >
                <ValidationIssueList issues={data.issues} />
              </Card>
              {departments.length > 0 ? (
                <Card
                  flush
                  title={t("dashboard.departmentLeaderboard")}
                  description={t("dashboard.departmentLeaderboardIntro")}
                >
                  <div className="px-4 py-4 sm:px-5">
                    <div className="w-full sm:w-72">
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
                  </div>
                  {departmentId && deptDashboard.isError ? (
                    <div className="px-4 pb-4 sm:px-5">
                      <QueryFailure error={deptDashboard.error} />
                    </div>
                  ) : departmentId && !deptDashboard.data ? (
                    <div className="px-4 pb-5 sm:px-5">
                      <LinesPlaceholder lines={3} />
                    </div>
                  ) : departmentId && deptDashboard.data ? (
                    <DepartmentScores data={deptDashboard.data} />
                  ) : null}
                </Card>
              ) : null}
            </div>
            <div className="space-y-5">
              <Card
                title={t("dashboard.formulaTitle")}
                action={<CardLink href="/scoring/formulas">{t("dashboard.openFormulas")}</CardLink>}
              >
                {data.current_formula ? (
                  <bdi className="heading block text-3xl leading-none font-bold text-navy normal-case!">
                    {data.current_formula}
                  </bdi>
                ) : (
                  <p className="text-sm text-muted">{t("dashboard.noFormula")}</p>
                )}
                {activeConfig.data ? (
                  <p className="mt-2 text-sm text-muted">
                    {t("dashboard.activeConfigHint", {
                      early: decimal(activeConfig.data.tf_early, 2),
                      onTime: decimal(activeConfig.data.tf_on_time, 2),
                      cap: decimal(activeConfig.data.revision_cap, 2),
                    })}
                  </p>
                ) : null}
              </Card>
              <Card
                flush
                title={t("dashboard.recentTitle")}
                action={<CardLink href="/scoring/audit">{t("dashboard.openAudit")}</CardLink>}
              >
                <AuditTimeline entries={data.recent} compact />
              </Card>
            </div>
          </div>
        </>
      )}
    </PageShell>
  );
}

function CardLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex items-center gap-1.5 text-sm font-semibold text-muted transition-colors hover:text-racing"
    >
      {children}
      <ArrowRight className="size-4 rtl:rotate-180" aria-hidden="true" />
    </Link>
  );
}

const STEP_BARS = {
  good: "bg-green",
  attention: "bg-amber",
  late: "bg-racing",
  running: "bg-progress",
  none: "bg-steel",
};

/** The season's scoring from start to end: its data, the last calculation, the publication. */
function Steps({ data }: { data: ScoringDashboard }) {
  const t = useTranslations("Scoring");
  const when = useWhen();
  const run = data.latest_run;
  const published = data.published_run;
  return (
    <ol className="grid gap-px overflow-hidden rounded-lg border border-line bg-line shadow-card lg:grid-cols-3">
      <Step number={1} title={t("tabs.data")} href="/scoring/data" state={data.issues.length ? "attention" : "good"}>
        <StepLine label={t("dashboard.issues")} attention={data.issues.length > 0}>
          {data.issues.length}
        </StepLine>
        <StepLine label={t("dashboard.deliverables")}>{data.deliverables}</StepLine>
        <StepLine label={t("dashboard.departments")}>{data.departments}</StepLine>
        <StepLine label={t("dashboard.validated")}>{data.validated}</StepLine>
        <StepLine label={t("dashboard.qualityComplete")} hint={t("dashboard.ofValidated", { count: data.validated })}>
          {data.quality_complete}
        </StepLine>
      </Step>
      <Step
        number={2}
        title={t("tabs.runs")}
        href={run ? `/scoring/runs/${run.id}` : "/scoring/runs"}
        state={!run ? "none" : run.status === "failed" ? "late" : run.status === "completed" ? "good" : "running"}
      >
        <StepLine
          label={t("dashboard.latestRun")}
          hint={
            run ? (
              <span className="flex flex-wrap items-center gap-x-1.5 gap-y-1">
                {when.dateTime(run.completed_at ?? run.triggered_at)} · <bdi>{run.formula_version}</bdi>
                <RunStatusBadge status={run.status} />
              </span>
            ) : (
              t("dashboard.noRun")
            )
          }
        >
          {run ? `#${run.id}` : "—"}
        </StepLine>
        <StepLine label={t("dashboard.members")} hint={t("dashboard.membersHint")}>
          {data.members}
        </StepLine>
      </Step>
      <Step
        number={3}
        title={t("dashboard.publication")}
        href={published ? `/scoring/runs/${published.id}` : undefined}
        state={published ? "good" : "none"}
      >
        <li className="py-3">
          <p className="font-display text-2xl leading-tight font-bold text-navy">
            {published ? t("published") : t("notPublished")}
          </p>
          {published ? (
            <p className="mt-0.5 text-xs text-muted">
              {t("dashboard.publishedRun", { id: published.id, date: when.dateTime(published.published_at) })}
            </p>
          ) : null}
        </li>
      </Step>
    </ol>
  );
}

function Step({
  number,
  title,
  href,
  state,
  children,
}: {
  number: number;
  title: string;
  href?: string;
  state: keyof typeof STEP_BARS;
  children: ReactNode;
}) {
  return (
    <li className="relative bg-surface px-4 pt-5 pb-2 sm:px-5">
      <span className={cn("absolute inset-x-0 top-0 h-1", STEP_BARS[state])} aria-hidden="true" />
      <h2 className="heading flex items-baseline gap-3 border-b border-line pb-3 text-lg leading-tight font-bold tracking-wide text-navy">
        <span className="text-2xl leading-none text-subtle" aria-hidden="true">
          {number}
        </span>
        {href ? (
          <Link
            href={href}
            className="inline-flex flex-1 items-center justify-between gap-2 transition-colors hover:text-racing"
          >
            {title}
            <ArrowRight className="size-4 text-muted rtl:rotate-180" aria-hidden="true" />
          </Link>
        ) : (
          title
        )}
      </h2>
      <ul className="divide-y divide-line">{children}</ul>
    </li>
  );
}

function StepLine({
  label,
  hint,
  attention,
  children,
}: {
  label: string;
  hint?: ReactNode;
  attention?: boolean;
  children: ReactNode;
}) {
  return (
    <li className="flex items-center justify-between gap-4 py-2.5 text-sm">
      <div className="min-w-0">
        <p className="text-ink">{label}</p>
        {hint ? <div className="mt-0.5 text-xs text-muted">{hint}</div> : null}
      </div>
      <span
        className={cn(
          "shrink-0 font-display text-2xl leading-none font-bold tabular-nums",
          attention ? "rounded bg-warning-soft px-2 py-1 text-warning" : "text-navy",
        )}
      >
        {children}
      </span>
    </li>
  );
}

function DepartmentScores({ data }: { data: DepartmentScoringDashboard }) {
  const t = useTranslations("Scoring");
  const decimal = useDecimal();
  return (
    <>
      <StatStrip
        label={data.department.name}
        className="rounded-none border-x-0 shadow-none"
        stats={[
          { key: "total", label: t("dashboard.departmentTotal"), value: decimal(data.total_points, 3) },
          { key: "deliverables", label: t("dashboard.departmentDeliverables"), value: data.deliverables_scored },
          { key: "members", label: t("dashboard.departmentMembers"), value: data.member_count },
        ]}
      />
      {data.members.length === 0 ? (
        <NothingHere>{t("dashboard.departmentEmpty")}</NothingHere>
      ) : (
        <TableFrame label={t("dashboard.departmentLeaderboard")}>
          <thead>
            <tr>
              <th className={th}>{t("rankings.rank")}</th>
              <th className={th}>{t("rankings.member")}</th>
              <th className={thEnd}>{t("rankings.deliverables")}</th>
              <th className={thEnd}>{t("rankings.total")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {data.members.map((row) => (
              <tr key={row.member_id} data-testid="dept-ranking-row">
                <td className={td}>#{row.rank}</td>
                <td className={td}>
                  <Link
                    href={`/scoring/members/${row.member_id}`}
                    className="font-semibold text-navy hover:text-racing"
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
    </>
  );
}
