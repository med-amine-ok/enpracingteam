"use client";

import { ArrowDown, ArrowUp, Download, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { downloadFile, toCsv } from "@/lib/csv";
import { cn } from "@/lib/utils";
import type { MemberRankingRow, Run } from "./api";
import { useRunRankings } from "./queries";
import { PublishControl } from "./runs";
import {
  Fact,
  LevelBadge,
  NothingHere,
  PanelPlaceholder,
  PublishedBadge,
  QueryFailure,
  RunStatusBadge,
  ScoringGate,
  ScoringHeader,
  ScoringNotFound,
  TableFrame,
  memberName,
  td,
  tdEnd,
  th,
  thEnd,
  useDecimal,
  useScoringRights,
  useWhen,
} from "./scoring-parts";

type SortKey = "rank" | "total";

/** A calculation run: its issues, the members' and departments' rankings, a CSV export (guide §14.3–14.4). */
export function RunDetailPage() {
  return (
    <ScoringGate require="publish">
      <RunDetail />
    </ScoringGate>
  );
}

/** The members in the order asked: by the backend's rank, or by the backend's total. Nothing is recomputed. */
export function sortRankings(rows: MemberRankingRow[], key: SortKey, ascending: boolean) {
  const sorted = [...rows].sort((a, b) =>
    key === "rank" ? a.rank - b.rank || a.name.localeCompare(b.name) : Number(a.total) - Number(b.total),
  );
  return ascending ? sorted : sorted.reverse();
}

function RunDetail() {
  const t = useTranslations("Scoring");
  const rights = useScoringRights();
  const { id } = useParams<{ id: string }>();
  const runId = Number(id);
  const [department, setDepartment] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; ascending: boolean }>({ key: "rank", ascending: true });
  const all = useRunRankings(runId);
  const filtered = useRunRankings(runId, department);
  const decimal = useDecimal();

  const members = useMemo(() => {
    const words = search.trim().toLocaleLowerCase();
    const rows = (filtered.data?.members ?? []).filter((row) => !words || row.name.toLocaleLowerCase().includes(words));
    return sortRankings(rows, sort.key, sort.ascending);
  }, [filtered.data, search, sort]);

  if (!Number.isInteger(runId) || runId <= 0) {
    return <ScoringNotFound />;
  }
  if (all.isError) {
    return <QueryFailure error={all.error} />;
  }
  if (!all.data) {
    return (
      <PageShell>
        <PanelPlaceholder lines={6} />
      </PageShell>
    );
  }
  const run = all.data.run;
  const departmentName = all.data.departments.find((item) => item.department_id === department)?.name;

  const toggle = (key: SortKey) =>
    setSort((current) =>
      current.key === key ? { key, ascending: !current.ascending } : { key, ascending: key === "rank" },
    );
  const exportCsv = () => {
    const rows = [
      [t("rankings.rank"), t("rankings.member"), t("rankings.total"), t("rankings.deliverables")],
      ...members.map((row) => [row.rank, row.name, row.total, row.deliverables]),
    ];
    const suffix = department ? `-dept-${department}` : "";
    downloadFile(`scoring-run-${run.id}${suffix}.csv`, toCsv(rows));
  };
  const sortHeader = (key: SortKey, label: string, end = false) => (
    <th
      className={end ? thEnd : th}
      aria-sort={sort.key === key ? (sort.ascending ? "ascending" : "descending") : "none"}
    >
      <button type="button" onClick={() => toggle(key)} className="inline-flex items-center gap-1 hover:text-ink">
        {label}
        {sort.key === key ? (
          sort.ascending ? (
            <ArrowUp className="size-3" aria-hidden="true" />
          ) : (
            <ArrowDown className="size-3" aria-hidden="true" />
          )
        ) : null}
      </button>
    </th>
  );

  return (
    <PageShell>
      <BackLink href="/scoring/runs">{t("runs.title")}</BackLink>
      <ScoringHeader current="runs" title={t("run.title", { id: run.id })}>
        <PublishArea run={run} />
      </ScoringHeader>
      <RunSummary run={run} />
      <Card flush title={t("run.issuesTitle")}>
        {run.issues?.length ? (
          <ul className="divide-y divide-line text-sm">
            {run.issues.map((issue, index) => (
              <li
                key={`${issue.deliverable ?? "run"}-${index}`}
                className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 px-4 py-3 sm:px-5"
              >
                <div className="min-w-0 flex-1 basis-56">
                  {issue.code || issue.title ? (
                    <p className="font-semibold break-words text-navy">
                      <bdi>{[issue.code, issue.title].filter(Boolean).join(" — ")}</bdi>
                    </p>
                  ) : null}
                  <p dir="auto" className="break-words text-muted rtl:text-right">
                    {issue.message}
                  </p>
                </div>
                <LevelBadge level={issue.level} />
              </li>
            ))}
          </ul>
        ) : (
          <NothingHere>{t("run.noIssues")}</NothingHere>
        )}
      </Card>
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-full sm:w-64">
          <SelectField
            label={t("department")}
            value={department ?? ""}
            onChange={(event) => setDepartment(event.target.value ? Number(event.target.value) : null)}
          >
            <option value="">{t("allDepartments")}</option>
            {all.data.departments
              .filter((item) => item.department_id != null)
              .map((item) => (
                <option key={item.department_id} value={item.department_id ?? ""}>
                  {item.name}
                </option>
              ))}
          </SelectField>
        </div>
        <div className="w-full sm:w-64">
          <TextField
            label={t("rankings.search")}
            type="search"
            icon={<Search />}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
        <Button variant="secondary" onClick={exportCsv} disabled={!members.length}>
          <Download className="size-4" aria-hidden="true" />
          {t("rankings.export")}
        </Button>
      </div>
      <Card
        flush
        title={t("rankings.membersTitle")}
        description={departmentName ? t("rankings.inDepartment", { name: departmentName }) : undefined}
      >
        {filtered.isError ? (
          <QueryFailure error={filtered.error} />
        ) : !filtered.data ? (
          <NothingHere>{t("loading")}</NothingHere>
        ) : members.length === 0 ? (
          <NothingHere>{t("rankings.empty")}</NothingHere>
        ) : (
          <TableFrame label={t("rankings.membersTitle")}>
            <thead>
              <tr>
                {sortHeader("rank", t("rankings.rank"))}
                <th className={th}>{t("rankings.member")}</th>
                {sortHeader("total", t("rankings.total"), true)}
                <th className={thEnd}>{t("rankings.deliverables")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {members.map((row) => (
                <tr key={row.member_id} data-testid="ranking-row">
                  <td className={td}>{row.rank}</td>
                  <td className={td}>
                    {rights.admin ? (
                      <Link
                        href={`/scoring/members/${row.member_id}?run=${run.id}`}
                        className="font-semibold text-navy hover:text-racing"
                      >
                        <bdi>{row.name}</bdi>
                      </Link>
                    ) : (
                      <span className="font-medium text-ink">
                        <bdi>{row.name}</bdi>
                      </span>
                    )}
                  </td>
                  <td className={tdEnd}>{decimal(row.total)}</td>
                  <td className={tdEnd}>{row.deliverables}</td>
                </tr>
              ))}
            </tbody>
          </TableFrame>
        )}
      </Card>
      <Card flush title={t("rankings.departmentsTitle")}>
        {!filtered.data || filtered.data.departments.length === 0 ? (
          <NothingHere>{t("rankings.empty")}</NothingHere>
        ) : (
          <TableFrame label={t("rankings.departmentsTitle")}>
            <thead>
              <tr>
                <th className={th}>{t("rankings.rank")}</th>
                <th className={th}>{t("department")}</th>
                <th className={thEnd}>{t("rankings.total")}</th>
                <th className={thEnd}>{t("rankings.memberCount")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {filtered.data.departments.map((row) => (
                <tr key={row.department_id ?? "none"}>
                  <td className={td}>{row.rank}</td>
                  <td className={td}>
                    <bdi>{row.name || "—"}</bdi>
                  </td>
                  <td className={tdEnd}>{decimal(row.total)}</td>
                  <td className={tdEnd}>{row.member_count}</td>
                </tr>
              ))}
            </tbody>
          </TableFrame>
        )}
      </Card>
    </PageShell>
  );
}

function PublishArea({ run }: { run: Run }) {
  const rights = useScoringRights();
  return rights.publish ? <PublishControl run={run} /> : null;
}

function RunSummary({ run }: { run: Run }) {
  const t = useTranslations("Scoring");
  const when = useWhen();
  return (
    <div className="grid overflow-hidden rounded-lg border border-line bg-surface shadow-card lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
      <dl className="grid grid-cols-3 gap-px bg-line max-lg:border-b max-lg:border-line lg:border-e lg:border-line">
        <Count label={t("runs.records")} value={run.records_processed ?? 0} />
        <Count
          label={t("runs.warnings")}
          value={run.warnings_count ?? 0}
          tone={run.warnings_count ? "amber" : undefined}
        />
        <Count label={t("runs.errors")} value={run.errors_count ?? 0} tone={run.errors_count ? "racing" : undefined} />
      </dl>
      <div className="space-y-4 p-4 text-sm sm:p-5">
        <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
          <Fact label={t("season")}>
            <bdi>{run.season_label}</bdi>
          </Fact>
          <Fact label={t("formula")}>
            <bdi>{run.formula_version}</bdi>
          </Fact>
          <Fact label={t("runs.status")}>
            <RunStatusBadge status={run.status} />
          </Fact>
          <Fact label={t("runs.time")}>{when.dateTime(run.triggered_at)}</Fact>
          <Fact label={t("run.completedAt")}>{when.dateTime(run.completed_at)}</Fact>
          <Fact label={t("run.triggeredBy")}>
            <bdi>{memberName(run.triggered_by)}</bdi>
          </Fact>
          <div className="col-span-full">
            <Fact label={t("runs.publication")}>
              <span className="inline-flex flex-wrap items-center gap-1.5">
                <PublishedBadge published={run.is_published} />
                {run.is_published ? `${when.dateTime(run.published_at)} · ${memberName(run.published_by)}` : null}
              </span>
            </Fact>
          </div>
        </dl>
        {run.notes ? (
          <p dir="auto" className="break-words whitespace-pre-line text-muted rtl:text-right">
            {t("run.notesLine", { notes: run.notes })}
          </p>
        ) : null}
      </div>
    </div>
  );
}

function Count({ label, value, tone }: { label: string; value: number; tone?: "amber" | "racing" }) {
  return (
    <div className="relative flex flex-col justify-center bg-surface px-3 py-4 sm:px-5">
      {tone ? (
        <span
          className={cn("absolute inset-x-0 top-0 h-[3px]", tone === "racing" ? "bg-racing" : "bg-amber")}
          aria-hidden="true"
        />
      ) : null}
      <dt className="text-xs break-words text-muted">{label}</dt>
      <dd
        className={cn(
          "mt-1.5 font-display text-3xl leading-none font-bold tabular-nums",
          tone === "racing" ? "text-racing" : "text-navy",
        )}
      >
        {value}
      </dd>
    </div>
  );
}
