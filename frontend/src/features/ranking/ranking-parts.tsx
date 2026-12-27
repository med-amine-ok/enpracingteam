"use client";

import { HandHeart, Trophy, UsersRound } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageShell } from "@/components/ui/page-shell";
import { PageTabs } from "@/components/ui/page-tabs";
import { ProgressBar } from "@/components/ui/progress-bar";
import { SelectField } from "@/components/ui/select-field";
import { useMe } from "@/features/auth/use-me";
import { Link } from "@/i18n/navigation";
import { ApiError } from "@/lib/api/errors";
import { CLUB_TIME_ZONE } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { PARTS, type Criterion, type RankingCategory, type Score, type ScoredWork } from "./api";
import { useRankingRights } from "./queries";

/** Generic 404 alert used for Option B confidentiality stealth (never reveals ranking exists). */
export function RankingNotFound() {
  const tErrors = useTranslations("Errors");
  return (
    <div className="mx-auto max-w-3xl py-10">
      <Alert tone="info">{tErrors("notFound")}</Alert>
    </div>
  );
}

export function isRankingNotFound(error: unknown) {
  return error instanceof ApiError && error.status === 404;
}

/**
 * Option B Strict Club-Wide Confidentiality gate for all `/ranking/*` screens.
 * Unauthorized users immediately receive a generic 404 screen with zero ranking API calls
 * and zero ranking vocabulary rendered in the DOM.
 */
export function RankingGate({ children }: { children: ReactNode }) {
  const me = useMe();
  if (me.isPending) {
    return (
      <PageShell>
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      </PageShell>
    );
  }
  if (!me.data?.capabilities?.ranking?.can_access_monthly) {
    return <RankingNotFound />;
  }
  return <>{children}</>;
}

const CATEGORY_TONES: Record<RankingCategory, BadgeTone> = {
  A: "success",
  B: "info",
  C: "neutral",
  D: "warning",
  E: "danger",
};

export function CategoryBadge({ category }: { category: RankingCategory | "" }) {
  const t = useTranslations("Ranking");
  if (!category) {
    return null;
  }
  return <Badge tone={CATEGORY_TONES[category]}>{t(`categoryName.${category}`)}</Badge>;
}

/** "86,5" or "—": a score out of 100 in the reader's language. */
export function useScore() {
  const format = useFormatter();
  return (value: number | null | undefined) =>
    value == null ? "—" : format.number(value, { maximumFractionDigits: 1, numberingSystem: "latn" });
}

/** "octobre 2026" from "2026-10". */
export function useMonthName() {
  const format = useFormatter();
  return (key: string) =>
    format.dateTime(new Date(`${key}-15T12:00:00Z`), {
      month: "long",
      year: "numeric",
      timeZone: CLUB_TIME_ZONE,
      numberingSystem: "latn",
    });
}

/** "2026-10": the month of a date, in Algiers. */
export function monthKey(date: Date) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: CLUB_TIME_ZONE, year: "numeric", month: "2-digit" }).format(date);
}

/** The month before "2026-10": "2026-09". */
export function previousMonth(key: string) {
  const [year, month] = key.split("-").map(Number);
  return month === 1 ? `${year - 1}-12` : `${year}-${String(month - 1).padStart(2, "0")}`;
}

/** The current month and the eleven before it. */
export function lastMonths(current: string, count = 12) {
  const months = [current];
  while (months.length < count) {
    months.push(previousMonth(months[months.length - 1]));
  }
  return months;
}

export function MonthSelect({
  value,
  months,
  onChange,
}: {
  value: string;
  months: string[];
  onChange: (month: string) => void;
}) {
  const t = useTranslations("Ranking");
  const monthName = useMonthName();
  return (
    <SelectField label={t("monthLabel")} value={value} onChange={(event) => onChange(event.target.value)}>
      {months.map((month) => (
        <option key={month} value={month}>
          {monthName(month)}
        </option>
      ))}
    </SelectField>
  );
}

/** My score | Team (Superuser, Ranking Governance, Team Lead 4A, Team Manager 4B) | Contributions. */
export function RankingTabs({ current }: { current: "mine" | "team" | "contributions" }) {
  const t = useTranslations("Ranking");
  const me = useMe();
  const rights = useRankingRights(Boolean(me.data?.capabilities?.ranking?.can_access_monthly));
  const tabs = [
    { key: "mine", href: "/ranking", icon: Trophy, label: t("mineTab") },
    ...(rights.data?.team ? [{ key: "team", href: "/ranking/team", icon: UsersRound, label: t("teamTab") }] : []),
    { key: "contributions", href: "/ranking/contributions", icon: HandHeart, label: t("contributionsTab") },
  ];
  return <PageTabs label={t("tabsNav")} tabs={tabs} current={current} />;
}

/** What counted in the month; without links when `hrefOf` is left out (the tasks of the closed months are gone). */
function ScoredWorkList({ items, hrefOf }: { items: ScoredWork[]; hrefOf?: (id: number) => string }) {
  const t = useTranslations("Ranking");
  const format = useFormatter();
  const number = (value: number) => format.number(value, { maximumFractionDigits: 2, numberingSystem: "latn" });
  return (
    <ul className="divide-y divide-line">
      {items.map((item) => (
        <li
          key={item.id}
          className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 px-4 py-3 text-sm sm:px-5"
        >
          <span className="min-w-0 flex-1 basis-56 space-y-0.5">
            {hrefOf ? (
              <Link href={hrefOf(item.id)} className="font-semibold break-words text-navy hover:text-racing">
                <bdi>{item.title}</bdi>
              </Link>
            ) : (
              <bdi className="font-semibold break-words text-ink">{item.title}</bdi>
            )}
            <span className="block text-xs text-muted">
              {t("workLine", {
                points: number(item.points),
                quality: number(item.quality),
                timing: number(item.timing),
              })}
            </span>
          </span>
          {item.not_delivered ? <Badge tone="danger">{t("notDelivered")}</Badge> : null}
        </li>
      ))}
    </ul>
  );
}

const deliverableHref = (id: number) => `/work/deliverables/${id}`;

/** The month's score as the main figure, then its four parts with their weights and how each was made. */
export function ScorePanel({ score, month }: { score: Score; month: string }) {
  const t = useTranslations("Ranking");
  const format = useFormatter();
  const formatScore = useScore();
  // Shares of a budget: often below 1, so with their second decimal.
  const formatPoints = (value: number | null) =>
    value == null ? "—" : format.number(value, { maximumFractionDigits: 2, numberingSystem: "latn" });
  const { details } = score;
  const criterion = (label: string, value: Criterion) =>
    value.mark != null
      ? t("criterionMark", { label, mark: String(value.mark) })
      : value.na
        ? t("criterionNa", { label, reason: value.na })
        : t("criterionMissing", { label });
  const lines: Record<(typeof PARTS)[number]["key"], string[]> = {
    delivery: [
      ...(score.performance != null ? [t("performance", { value: formatScore(score.performance) })] : []),
      ...(score.load != null
        ? [t("load", { value: formatScore(score.load), reference: formatPoints(details.reference_load) })]
        : []),
    ],
    presence: [],
    reliability: [
      details.weeks_in_progress
        ? t("updates", { updated: String(details.weeks_updated), weeks: String(details.weeks_in_progress) })
        : t("noWeeks"),
      details.communication_mark != null
        ? t("communication", { mark: String(details.communication_mark) }) +
          (details.communication_cap < 5
            ? ` (${t("communicationCap", { cap: String(details.communication_cap), count: details.late_blockers })})`
            : "")
        : t("noCommunication"),
    ],
    team: [
      t("contributionPoints", { count: String(details.contribution_points) }),
      criterion(t("workshop"), details.workshop),
      criterion(t("events"), details.events),
      ...(details.logistics_mark != null
        ? [t("criterionMark", { label: t("logistics"), mark: String(details.logistics_mark) })]
        : []),
      ...(details.effort_mark != null
        ? [t("criterionMark", { label: t("effort"), mark: String(details.effort_mark) })]
        : []),
    ],
  };

  return (
    <div className="grid overflow-hidden rounded-lg border border-line bg-surface shadow-card lg:grid-cols-[minmax(0,1fr)_minmax(0,2.3fr)]">
      <div className="flex flex-col justify-between gap-6 bg-navy p-5 text-white sm:p-6">
        <div className="space-y-4">
          <h2 className="text-sm font-semibold text-steel first-letter:uppercase">{month}</h2>
          <div>
            <p className="text-sm text-steel">{t("final")}</p>
            {score.final == null ? (
              <p className="heading mt-1 text-3xl leading-tight font-bold">{t("notCalculable")}</p>
            ) : (
              <p className="heading mt-1 text-5xl leading-none font-extrabold whitespace-nowrap tabular-nums lg:text-3xl xl:text-5xl">
                <bdi dir="ltr">{t("outOf100", { score: formatScore(score.final) })}</bdi>
              </p>
            )}
          </div>
          <p className="flex flex-wrap items-center gap-2 empty:hidden">
            <CategoryBadge category={score.category} />
            {score.provisional ? <Badge tone="warning">{t("provisional")}</Badge> : null}
          </p>
        </div>
        {score.ranking_score != null || score.rank != null ? (
          <dl className="space-y-3 border-t border-white/15 pt-4">
            {score.ranking_score != null ? (
              <div className="flex items-center justify-between gap-4">
                <dt className="text-sm">
                  {t("rankingScore")}
                  <span className="block text-xs text-steel">{t("rankingScoreHint")}</span>
                </dt>
                <dd className="font-display text-2xl leading-none font-bold tabular-nums">
                  {formatScore(score.ranking_score)}
                </dd>
              </div>
            ) : null}
            {score.rank != null ? (
              <div className="flex items-center justify-between gap-4">
                <dt className="text-sm">{t("rank")}</dt>
                <dd className="font-display text-2xl leading-none font-bold tabular-nums">{score.rank}</dd>
              </div>
            ) : null}
          </dl>
        ) : null}
      </div>
      <ul className="grid gap-px bg-line sm:grid-cols-2">
        {PARTS.map(({ key, weight }) => {
          const value = score[key];
          return (
            <li key={key} className="space-y-3 bg-surface p-4 sm:p-5">
              <div className="flex items-baseline justify-between gap-3">
                <p className="heading text-lg leading-tight font-bold text-navy">
                  {t(`part.${key}`)}{" "}
                  <span className="font-sans text-sm font-normal text-muted not-italic">
                    {t("weight", { weight: String(weight) })}
                  </span>
                </p>
                <span
                  className={cn(
                    "font-display text-3xl leading-none font-bold tabular-nums",
                    value == null ? "text-muted" : "text-navy",
                  )}
                >
                  {formatScore(value)}
                </span>
              </div>
              {/* No bar without a mark: an empty one would read as a 0. */}
              {value == null ? null : <ProgressBar value={value} label={t(`part.${key}`)} className="block" />}
              {lines[key].length > 0 ? (
                <div className="space-y-0.5">
                  {lines[key].map((line) => (
                    <p key={line} className="text-sm text-muted">
                      {line}
                    </p>
                  ))}
                </div>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** The deliverables behind the score, then those that wait for a quality mark. */
export function CountedWork({ score }: { score: Score }) {
  const t = useTranslations("Ranking");
  const { details } = score;
  return (
    <>
      {details.tasks.length > 0 ? (
        <Card flush title={t("tasksTitle")} description={t("closedMonth")}>
          <ScoredWorkList items={details.tasks} />
        </Card>
      ) : (
        <Card flush title={t("deliverablesTitle")}>
          {details.deliverables.length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noDeliverables")}</p>
          ) : (
            <ScoredWorkList items={details.deliverables} hrefOf={deliverableHref} />
          )}
        </Card>
      )}
      {details.unmarked.length > 0 ? (
        <Card flush title={t("unmarkedTitle")} description={t("unmarkedHint")}>
          <ul className="divide-y divide-line text-sm">
            {details.unmarked.map((item) => (
              <li key={item.id} className="px-4 py-3 sm:px-5">
                <Link href={deliverableHref(item.id)} className="font-semibold break-words text-navy hover:text-racing">
                  <bdi>{item.title}</bdi>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
    </>
  );
}
