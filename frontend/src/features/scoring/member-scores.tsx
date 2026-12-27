"use client";

import { useTranslations } from "next-intl";
import { useParams, useSearchParams } from "next/navigation";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { PageShell } from "@/components/ui/page-shell";
import { Link } from "@/i18n/navigation";
import type { ScoreSnapshot } from "./api";
import { useMemberScores, useRun } from "./queries";
import {
  Fact,
  NothingHere,
  PanelPlaceholder,
  QueryFailure,
  ScoringGate,
  ScoringHeader,
  ScoringNotFound,
  TableFrame,
  memberName,
  td,
  tdEnd,
  th,
  thEnd,
  severityLabel,
  useDecimal,
  useWhen,
} from "./scoring-parts";

/** A member's score traced to every contributing Deliverable (guide §14.2), all values from the backend. */
export function MemberScoresPage() {
  return (
    <ScoringGate>
      <MemberScores />
    </ScoringGate>
  );
}

function deliverableLabel(score: ScoreSnapshot) {
  const { code, title } = score.deliverable;
  return code ? `${code} — ${title}` : title;
}

function workOrderLabel(score: ScoreSnapshot) {
  const { code, title } = score.deliverable.work_order;
  return code ? `${code} — ${title}` : title;
}

function MemberScores() {
  const t = useTranslations("Scoring");
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const memberId = Number(id);
  const runParam = Number(params.get("run"));
  const runId = Number.isInteger(runParam) && runParam > 0 ? runParam : null;
  const scores = useMemberScores(memberId, runId);
  const run = useRun(runId);
  const decimal = useDecimal();
  const when = useWhen();

  if (!Number.isInteger(memberId) || memberId <= 0) {
    return <ScoringNotFound />;
  }
  if (scores.isError) {
    return <QueryFailure error={scores.error} />;
  }
  if (!scores.data) {
    return (
      <PageShell>
        <PanelPlaceholder lines={6} />
      </PageShell>
    );
  }
  const data = scores.data;
  const member = data.scores[0]?.member ?? data.earlier[0]?.member;
  const name = member ? memberName(member) : t("member.unknown", { id: memberId });
  const formulas = [...new Set(data.scores.map((score) => score.formula_version))];
  const calculatedAt = data.scores.reduce<string | null>(
    (latest, score) => (!latest || score.created_at > latest ? score.created_at : latest),
    null,
  );
  const departments = [...new Set(data.scores.map((score) => score.department_name).filter(Boolean))];

  return (
    <PageShell>
      <BackLink href={runId ? `/scoring/runs/${runId}` : "/scoring/runs"}>
        {runId ? t("run.title", { id: runId }) : t("runs.title")}
      </BackLink>
      <ScoringHeader current="runs" title={<bdi>{name}</bdi>} description={t("member.intro")} />
      <div className="grid overflow-hidden rounded-lg border border-line bg-surface shadow-card lg:grid-cols-[minmax(0,1fr)_minmax(0,2.3fr)]">
        <div className="bg-navy p-5 text-white sm:p-6">
          <p className="text-sm text-steel">{t("member.total")}</p>
          <p className="heading mt-1 text-5xl leading-none font-extrabold tabular-nums" data-testid="member-total">
            {decimal(data.total)}
          </p>
          <p className="mt-4 text-sm text-steel">
            {t("member.deliverableCount")}{" "}
            <span className="font-display text-lg font-bold text-white">{data.scores.length}</span>
          </p>
        </div>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-4 p-4 text-sm sm:p-5 lg:grid-cols-3">
          <Fact label={t("season")}>
            {runId ? <bdi>{run.data?.season_label ?? "…"}</bdi> : t("member.currentScores")}
          </Fact>
          <Fact label={t("department")}>
            <bdi>{departments.join(", ") || "—"}</bdi>
          </Fact>
          <Fact label={t("formula")}>
            <bdi>{formulas.join(", ") || "—"}</bdi>
          </Fact>
          <Fact label={t("member.calculatedAt")}>{when.dateTime(calculatedAt)}</Fact>
          <Fact label={t("member.run")}>
            {runId ? (
              <Link href={`/scoring/runs/${runId}`} className="font-semibold text-navy hover:text-racing">
                #{runId}
              </Link>
            ) : (
              [...new Set(data.scores.map((score) => score.calculation_run).filter(Boolean))]
                .map((value) => `#${value}`)
                .join(", ") || "—"
            )}
          </Fact>
        </dl>
      </div>
      <Card flush title={t("member.deliverablesTitle")}>
        {data.scores.length === 0 ? (
          <NothingHere>{t("member.empty")}</NothingHere>
        ) : (
          <ul className="divide-y divide-line">
            {data.scores.map((score) => (
              <ScoreCard key={score.id} score={score} />
            ))}
          </ul>
        )}
      </Card>
      <Card flush title={t("member.earlierTitle")} description={t("member.earlierIntro")}>
        {data.earlier.length === 0 ? (
          <NothingHere>{t("member.noEarlier")}</NothingHere>
        ) : (
          <EarlierScores rows={data.earlier} />
        )}
      </Card>
    </PageShell>
  );
}

function EarlierScores({ rows }: { rows: ScoreSnapshot[] }) {
  const t = useTranslations("Scoring");
  const decimal = useDecimal();
  const when = useWhen();
  const columns: Column<ScoreSnapshot>[] = [
    {
      key: "deliverable",
      header: t("member.deliverable"),
      cell: (score) => <bdi className="font-semibold break-words text-navy">{deliverableLabel(score)}</bdi>,
    },
    {
      key: "run",
      header: t("member.run"),
      cell: (score) =>
        score.calculation_run ? (
          <Link href={`/scoring/runs/${score.calculation_run}`} className="font-semibold text-navy hover:text-racing">
            #{score.calculation_run}
          </Link>
        ) : (
          "—"
        ),
    },
    { key: "formula", header: t("formulas.code"), cell: (score) => <bdi>{score.formula_version}</bdi> },
    {
      key: "quality",
      header: t("member.qualityFactor"),
      numeric: true,
      cell: (score) => decimal(score.quality_factor),
    },
    { key: "time", header: t("member.timeFactor"), numeric: true, cell: (score) => decimal(score.time_factor) },
    {
      key: "earned",
      header: t("member.earned"),
      numeric: true,
      className: "text-navy",
      cell: (score) => decimal(score.earned_points),
    },
    { key: "date", header: t("member.calculatedAt"), cell: (score) => when.dateTime(score.created_at) },
    {
      key: "state",
      header: t("member.state"),
      cell: (score) => (
        <span className="@max-3xl:text-end">
          {score.is_superseded ? (
            <Badge>{t("member.superseded")}</Badge>
          ) : (
            <Badge tone="success">{t("member.currentSnapshot")}</Badge>
          )}
          {score.superseded_reason ? (
            <span className="mt-1 block text-xs text-muted" dir="auto">
              {score.superseded_reason}
            </span>
          ) : null}
        </span>
      ),
    },
  ];
  return (
    <DataTable
      label={t("member.earlierTitle")}
      columns={columns}
      rows={rows}
      rowKey={(score) => score.id}
      className="rounded-none border-0 shadow-none"
    />
  );
}

/** One Deliverable's contribution: every input and factor the backend used, and the points it gave. */
function ScoreCard({ score }: { score: ScoreSnapshot }) {
  const t = useTranslations("Scoring");
  const decimal = useDecimal();
  const when = useWhen();
  const rounds = score.revision_rounds ?? [];
  return (
    <li className="px-4 py-4 sm:px-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 basis-56">
          <p className="font-semibold break-words text-navy">
            <bdi>{deliverableLabel(score)}</bdi>
          </p>
          <p className="text-xs text-muted">
            {t("member.workOrder")} <bdi>{workOrderLabel(score)}</bdi> · <bdi>{score.department_name || "—"}</bdi>
          </p>
        </div>
        <p className="text-end">
          <span className="block text-xs text-muted">{t("member.earned")}</span>
          <span className="font-display text-2xl leading-none font-bold text-navy tabular-nums">
            {decimal(score.earned_points)}
          </span>
        </p>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-3 lg:grid-cols-6">
        <Fact label={t("member.budgetTier")}>{score.budget_tier}</Fact>
        <Fact label={t("member.weight")}>{t("member.percent", { value: decimal(score.weight, 2) })}</Fact>
        <Fact label={t("member.allocated")}>{decimal(score.allocated_points)}</Fact>
        <Fact label={t("member.rawQuality")}>
          {score.raw_quality == null ? "—" : t("member.outOfFive", { value: decimal(score.raw_quality, 1) })}
        </Fact>
        <Fact label={t("member.qualityFactor")}>{decimal(score.quality_factor)}</Fact>
        <Fact label={t("member.revisionPenalty")}>{decimal(score.revision_penalty)}</Fact>
        <Fact label={t("member.timeFactor")}>{decimal(score.time_factor)}</Fact>
        <Fact label={t("member.delayRatio")}>{decimal(score.delay_ratio)}</Fact>
        <Fact label={t("member.effectiveDeadline")}>{when.date(score.effective_deadline)}</Fact>
        <Fact label={t("member.firstSubmission")}>{when.dateTime(score.first_submission_at)}</Fact>
        <Fact label={t("member.memberCount")}>{score.member_count}</Fact>
        <Fact label={t("formula")}>
          <bdi>{score.formula_version}</bdi>
        </Fact>
      </dl>
      {rounds.length ? (
        <details className="mt-3 text-sm">
          <summary className="w-fit cursor-pointer font-semibold text-navy hover:text-racing">
            {t("member.rounds", { count: rounds.length })}
          </summary>
          <div className="mt-2 overflow-hidden rounded-md border border-line">
            <TableFrame label={t("member.rounds", { count: rounds.length })}>
              <thead>
                <tr>
                  <th className={th}>{t("member.round")}</th>
                  <th className={th}>{t("member.severity")}</th>
                  <th className={th}>{t("member.attributable")}</th>
                  <th className={thEnd}>{t("member.escalation")}</th>
                  <th className={thEnd}>{t("member.penalty")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rounds.map((round) => (
                  <tr key={round.round}>
                    <td className={td}>{round.round}</td>
                    <td className={td}>{severityLabel(t, round.severity)}</td>
                    <td className={td}>{round.attributable ? t("yes") : t("no")}</td>
                    <td className={tdEnd}>{decimal(round.escalation, 2)}</td>
                    <td className={tdEnd}>{decimal(round.penalty)}</td>
                  </tr>
                ))}
              </tbody>
            </TableFrame>
          </div>
        </details>
      ) : (
        <p className="mt-3 text-xs text-muted">{t("member.noRounds")}</p>
      )}
    </li>
  );
}
