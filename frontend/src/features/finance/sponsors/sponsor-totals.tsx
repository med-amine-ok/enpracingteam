"use client";

import { useTranslations } from "next-intl";
import { Card } from "@/components/ui/card";
import type { SponsorAmounts, SponsorshipSummary, SponsorshipType } from "./api";
import { Amounts } from "./sponsor-parts";

type Line = { key: string; name: string; count: number; amounts: SponsorAmounts[] };

/** What the sponsors of the table bring, by pack and by type. Both tables add up to the same total. */
export function SponsorTotals({ summary }: { summary: SponsorshipSummary }) {
  const t = useTranslations("Sponsors");
  const packs = summary.by_pack.map((row) => ({
    key: row.pack ?? "none",
    name: row.pack ?? t("totals.noPack"),
    count: row.count,
    amounts: row.amounts,
  }));
  const types = summary.by_type.map((row) => ({
    key: row.type ?? "none",
    name:
      row.type === null
        ? t("totals.noType")
        : row.type === "several"
          ? t("totals.several")
          : t(`type.${row.type as SponsorshipType}`),
    count: row.count,
    amounts: row.amounts,
  }));
  return (
    <div className="grid items-start gap-5 xl:grid-cols-2">
      <TotalsTable title={t("totals.byPack")} heading={t("table.pack")} lines={packs} />
      <TotalsTable
        title={t("totals.byType")}
        heading={t("table.type")}
        lines={types}
        note={types.some((line) => line.key === "several") ? t("totals.severalNote") : undefined}
      />
    </div>
  );
}

function TotalsTable({
  title,
  heading,
  lines,
  note,
}: {
  title: string;
  heading: string;
  lines: Line[];
  note?: string;
}) {
  const t = useTranslations("Sponsors");
  const head = "h-9 px-2 text-xs font-semibold text-muted last:pe-4 sm:px-3 sm:last:pe-5";
  const figure = "px-2 py-2 text-end tabular-nums last:pe-4 sm:px-3 sm:last:pe-5";
  return (
    <Card flush title={title}>
      <div className="overflow-x-auto">
        <table aria-label={title} className="w-full text-sm">
          <thead className="bg-canvas">
            <tr>
              <th scope="col" className={`${head} ps-4 text-start sm:ps-5`}>
                {heading}
              </th>
              <th scope="col" className={`${head} text-end`}>
                {t("totals.count")}
              </th>
              <th scope="col" className={`${head} text-end`}>
                {t("totals.agreed")}
              </th>
              <th scope="col" className={`${head} text-end`}>
                {t("totals.inHand")}
              </th>
              <th scope="col" className={`${head} text-end`}>
                {t("totals.expected")}
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {lines.map((line) => (
              <tr key={line.key} className={line.count === 0 && line.amounts.length === 0 ? "text-subtle" : "text-ink"}>
                <th scope="row" className="py-2 ps-4 pe-2 text-start font-medium sm:ps-5">
                  {line.name}
                </th>
                {/* The line "several types" only holds a value: its sponsors are counted in each of their types. */}
                <td className={figure}>{line.key === "several" ? "" : line.count}</td>
                <td className={`${figure} font-semibold`}>
                  <Amounts amounts={line.amounts} of="agreed" />
                </td>
                <td className={figure}>
                  <Amounts amounts={line.amounts} of="in_hand" />
                </td>
                <td className={`${figure} text-muted`}>
                  <Amounts amounts={line.amounts} of="expected" />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {note ? <p className="border-t border-line px-4 py-2.5 text-xs text-muted sm:px-5">{note}</p> : null}
    </Card>
  );
}
