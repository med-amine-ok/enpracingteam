"use client";

import { useNow, useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { errorText } from "@/lib/error-text";
import { useMyRanking } from "./queries";
import {
  CategoryBadge,
  CountedWork,
  MonthSelect,
  RankingGate,
  RankingNotFound,
  RankingTabs,
  ScorePanel,
  isRankingNotFound,
  lastMonths,
  monthKey,
  useMonthName,
  useScore,
} from "./ranking-parts";

/** The viewer's score: strictly gated under Option B confidentiality. */
export function MyRanking() {
  return (
    <RankingGate>
      <MyRankingContent />
    </RankingGate>
  );
}

function MyRankingContent() {
  const t = useTranslations("Ranking");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const now = useNow();
  const current = monthKey(now);
  const [month, setMonth] = useState(current);
  const mine = useMyRanking(month === current ? undefined : month);
  const monthName = useMonthName();
  const formatScore = useScore();

  if (mine.isError && isRankingNotFound(mine.error)) {
    return <RankingNotFound />;
  }

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.team")} title={t("title")} description={t("intro")} />
      <RankingTabs current="mine" />
      <Alert tone="info">{t("neverSanction")}</Alert>
      <div className="w-56">
        <MonthSelect value={month} months={lastMonths(current)} onChange={setMonth} />
      </div>
      {mine.isError ? (
        <Alert tone="error">{errorText(mine.error, tErrors)}</Alert>
      ) : !mine.data ? (
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      ) : (
        <>
          <ScorePanel score={mine.data.score} month={monthName(mine.data.month)} />
          <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            <div className="space-y-5">
              <CountedWork score={mine.data.score} />
            </div>
            <Card flush title={t("historyTitle")}>
              {mine.data.history.length === 0 ? (
                <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noHistory")}</p>
              ) : (
                <ul className="divide-y divide-line">
                  {mine.data.history.map((row) => (
                    <li key={row.month} className="space-y-1.5 px-4 py-3.5 sm:px-5">
                      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
                        <span className="font-semibold text-navy first-letter:uppercase">{monthName(row.month)}</span>
                        <span className="flex flex-wrap items-center gap-2">
                          <CategoryBadge category={row.category} />
                          {row.provisional ? <Badge tone="warning">{t("provisional")}</Badge> : null}
                        </span>
                      </div>
                      <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted">
                        <span className="font-semibold text-ink">
                          {t("labelled", { label: t("final"), value: formatScore(row.final) })}
                        </span>
                        <span>
                          {t("labelled", { label: t("rankingScore"), value: formatScore(row.ranking_score) })}
                        </span>
                        {row.rank != null ? (
                          <span>{t("labelled", { label: t("rank"), value: String(row.rank) })}</span>
                        ) : null}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </>
      )}
    </PageShell>
  );
}
