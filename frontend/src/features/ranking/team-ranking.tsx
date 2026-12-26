"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Megaphone } from "lucide-react";
import { useFormatter, useNow, useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { UnitMark } from "@/components/ui/unit-mark";
import { useUnitLivery } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { PARTS, publishMonth, type MonthRow, type MonthTable } from "./api";
import { rankingKeys, refreshRanking, useMonthTable, useRankingRights } from "./queries";
import {
  CategoryBadge,
  MonthSelect,
  RankingGate,
  RankingNotFound,
  RankingTabs,
  isRankingNotFound,
  lastMonths,
  monthKey,
  previousMonth,
  useMonthName,
  useScore,
} from "./ranking-parts";

/** A month's table: strictly gated under Option B confidentiality. */
export function TeamRanking() {
  return (
    <RankingGate>
      <TeamRankingContent />
    </RankingGate>
  );
}

function TeamRankingContent() {
  const t = useTranslations("Ranking");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const now = useNow();
  const current = monthKey(now);
  const [month, setMonth] = useState(previousMonth(current));
  const rights = useRankingRights();
  const table = useMonthTable(month, rights.data?.team ?? false);
  const monthName = useMonthName();
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const publish = useMutation({
    mutationFn: () => publishMonth(month),
    onSuccess: async (saved) => {
      queryClient.setQueryData(rankingKeys.month(month), saved);
      setConfirming(false);
      await refreshRanking(queryClient);
    },
  });

  if (
    (rights.isError && isRankingNotFound(rights.error)) ||
    (table.isError && isRankingNotFound(table.error)) ||
    (rights.data && !rights.data.team)
  ) {
    return <RankingNotFound />;
  }
  const data = table.data;

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.team")} title={t("teamTitle")} description={t("teamIntro")} />
      <RankingTabs current="team" />
      <Alert tone="info">{t("neverSanction")}</Alert>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-56">
          <MonthSelect value={month} months={lastMonths(current)} onChange={setMonth} />
        </div>
        {data?.permissions.publish && !confirming ? (
          <Button onClick={() => setConfirming(true)}>
            <Megaphone className="size-4" aria-hidden="true" />
            {data.published_at ? t("republish") : t("publish")}
          </Button>
        ) : null}
      </div>
      {data?.closed ? <Alert tone="info">{t("closedMonth")}</Alert> : null}
      {data && !data.published_at && data.missing_quality > 0 ? (
        <Alert tone="warning">{t("missingQuality", { count: data.missing_quality })}</Alert>
      ) : null}
      {confirming ? (
        <div className="flex flex-wrap items-center gap-3 rounded-md border border-line bg-surface p-3 shadow-card sm:px-5">
          <p className="text-sm text-ink">{t("publishConfirm", { month: monthName(month) })}</p>
          <Button size="sm" onClick={() => publish.mutate()} loading={publish.isPending} autoFocus>
            {t("confirmPublish")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setConfirming(false)}>
            {t("cancel")}
          </Button>
        </div>
      ) : null}
      {publish.isError ? <Alert tone="error">{errorText(publish.error, tErrors)}</Alert> : null}
      {table.isError ? (
        <Alert tone="error">{errorText(table.error, tErrors)}</Alert>
      ) : !data ? (
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      ) : (
        <Card
          flush
          title={monthName(data.month)}
          description={
            data.published_at
              ? t("publishedOn", {
                  date: format.dateTime(new Date(data.published_at), { dateStyle: "medium", numberingSystem: "latn" }),
                  name: data.published_by ? `${data.published_by.first_name} ${data.published_by.last_name}` : "—",
                })
              : t("notPublished")
          }
        >
          {data.rows.length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noRows")}</p>
          ) : (
            <MonthRows data={data} />
          )}
        </Card>
      )}
    </PageShell>
  );
}

function MonthRows({ data }: { data: MonthTable }) {
  const t = useTranslations("Ranking");
  const formatScore = useScore();
  const liveryOf = useUnitLivery();
  const figure = (value: number | null) => (
    <span className={value == null ? "text-muted" : "text-navy"}>{formatScore(value)}</span>
  );
  const columns: Column<MonthRow>[] = [
    {
      key: "member",
      header: t("member"),
      cell: (row) => (
        <Link
          href={`/ranking/members/${row.member.id}?month=${data.month}`}
          className="font-semibold text-navy hover:text-racing"
        >
          {row.member.first_name} {row.member.last_name}
        </Link>
      ),
    },
    { key: "rank", header: t("rank"), numeric: true, className: "text-navy", cell: (row) => row.rank ?? "—" },
    {
      key: "department",
      header: t("department"),
      cell: (row) =>
        !row.department ? (
          "—"
        ) : row.department.code ? (
          <UnitMark color={liveryOf(row.department.code, row.department.type).color}>{row.department.name}</UnitMark>
        ) : (
          <bdi>{row.department.name}</bdi>
        ),
    },
    ...PARTS.map(({ key }) => ({
      key,
      header: t(`part.${key}`),
      numeric: true,
      cell: (row: MonthRow) => formatScore(row[key]),
    })),
    { key: "final", header: t("final"), numeric: true, cell: (row) => figure(row.final) },
    { key: "score", header: t("rankingScore"), numeric: true, cell: (row) => formatScore(row.ranking_score) },
    {
      key: "category",
      header: t("category"),
      cell: (row) => (
        <span className="flex flex-wrap items-center gap-1.5 @max-3xl:justify-end">
          <CategoryBadge category={row.category} />
          {row.provisional ? <Badge tone="warning">{t("provisional")}</Badge> : null}
          {!row.category && !row.provisional ? "—" : null}
        </span>
      ),
    },
  ];
  return (
    <DataTable
      label={t("teamTitle")}
      columns={columns}
      rows={data.rows}
      rowKey={(row) => row.member.id}
      className="rounded-none border-0 shadow-none"
    />
  );
}
