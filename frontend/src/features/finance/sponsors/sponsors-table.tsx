"use client";

import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import { useDay } from "../finance-parts";
import type { Sponsorship, SponsorOrdering } from "./api";
import { inChargeOf, SponsorStatusBadge, useAmount, useTypeNames } from "./sponsor-parts";

type SortName = "sponsor_name" | "status" | "pack" | "value" | "confirmed_at" | "agreement_ends_at" | "managed_by";

type Column = {
  key: string;
  header: string;
  /** What the column is sorted by, when it can be. */
  sort?: SortName;
  numeric?: boolean;
  className?: string;
  cell: (sponsor: Sponsorship) => ReactNode;
};

/** Long texts are cut after two lines: they are whole on the page of the sponsor. */
function Clipped({ children }: { children: string }) {
  return (
    <span dir="auto" title={children} className="line-clamp-2 break-words rtl:text-right">
      {children}
    </span>
  );
}

/**
 * One sponsor per line, as in a sheet: it slides sideways when it is wider than the screen, while the column of the
 * companies stays in place. A click on a heading sorts by it, a second one the other way round.
 */
export function SponsorsTable({
  sponsors,
  ordering,
  onSort,
  withAmounts,
  busy,
}: {
  sponsors: Sponsorship[];
  ordering: SponsorOrdering;
  onSort: (ordering: SponsorOrdering) => void;
  /** Operations and the admins only. */
  withAmounts: boolean;
  /** The next page is being read. */
  busy?: boolean;
}) {
  const t = useTranslations("Sponsors");
  const day = useDay();
  const amount = useAmount();
  const typeNames = useTypeNames();
  const dash = <span className="text-subtle">—</span>;

  const columns: Column[] = [
    {
      key: "status",
      header: t("table.status"),
      sort: "status",
      cell: (sponsor) => <SponsorStatusBadge status={sponsor.status} />,
    },
    {
      key: "type",
      header: t("table.type"),
      className: "min-w-36",
      cell: (sponsor) => (sponsor.types.length > 0 ? typeNames(sponsor.types) : dash),
    },
    {
      key: "pack",
      header: t("table.pack"),
      sort: "pack",
      cell: (sponsor) =>
        sponsor.pack ? (
          <bdi dir="ltr" className="font-display text-base font-bold text-navy">
            {sponsor.pack}
          </bdi>
        ) : (
          dash
        ),
    },
    {
      key: "offer",
      header: t(withAmounts ? "table.offer" : "table.support"),
      className: "min-w-52 max-w-72",
      cell: (sponsor) =>
        sponsor.amount || sponsor.in_kind_description ? (
          <>
            {sponsor.amount ? (
              <span className="block font-semibold whitespace-nowrap text-ink tabular-nums">
                {amount(sponsor.amount, sponsor.currency)}
              </span>
            ) : null}
            {sponsor.in_kind_description ? <Clipped>{sponsor.in_kind_description}</Clipped> : null}
          </>
        ) : (
          dash
        ),
    },
    ...(withAmounts
      ? [
          {
            key: "value",
            header: t("table.value"),
            sort: "value",
            numeric: true,
            className: "whitespace-nowrap",
            cell: (sponsor) =>
              sponsor.total_value ? (
                <>
                  <span className="font-display text-base font-bold text-navy tabular-nums">
                    {amount(sponsor.total_value, sponsor.currency)}
                  </span>
                  {sponsor.estimated_value ? (
                    <span className="block text-xs text-muted">
                      {sponsor.amount
                        ? t("table.partEstimated", { amount: amount(sponsor.estimated_value, sponsor.currency) })
                        : t("table.estimated")}
                    </span>
                  ) : null}
                </>
              ) : (
                dash
              ),
          } satisfies Column,
        ]
      : []),
    {
      key: "contact",
      header: t("table.contact"),
      className: "min-w-44",
      cell: (sponsor) =>
        sponsor.contact_name || sponsor.contact_phone || sponsor.contact_email ? (
          <>
            {sponsor.contact_name ? <bdi className="block font-medium text-ink">{sponsor.contact_name}</bdi> : null}
            {sponsor.contact_phone ? (
              <bdi dir="ltr" className="block text-xs whitespace-nowrap">
                {sponsor.contact_phone}
              </bdi>
            ) : null}
            {sponsor.contact_email ? (
              <bdi dir="ltr" className="block text-xs">
                {sponsor.contact_email}
              </bdi>
            ) : null}
          </>
        ) : (
          dash
        ),
    },
    {
      key: "confirmed",
      header: t("table.confirmedAt"),
      sort: "confirmed_at",
      className: "whitespace-nowrap",
      cell: (sponsor) => (sponsor.confirmed_at ? day(sponsor.confirmed_at) : dash),
    },
    {
      key: "ends",
      header: t("table.endsAt"),
      sort: "agreement_ends_at",
      className: "whitespace-nowrap",
      cell: (sponsor) =>
        sponsor.agreement_ends_at ? (
          <span className={cn(sponsor.ends_soon && "font-semibold text-warning")}>
            {day(sponsor.agreement_ends_at)}
            {sponsor.ends_soon ? <span className="block text-xs">{t("endsSoon")}</span> : null}
          </span>
        ) : (
          dash
        ),
    },
    {
      key: "charge",
      header: t("table.inCharge"),
      sort: "managed_by",
      className: "whitespace-nowrap",
      cell: (sponsor) => (inChargeOf(sponsor) ? <bdi>{inChargeOf(sponsor)}</bdi> : dash),
    },
    {
      key: "notes",
      header: t("table.notes"),
      className: "min-w-52 max-w-72",
      cell: (sponsor) => (sponsor.notes ? <Clipped>{sponsor.notes}</Clipped> : dash),
    },
  ];

  const heading = "h-11 border-b border-line bg-canvas text-xs font-semibold whitespace-nowrap text-muted";
  // The first column stays while the others slide under it.
  const fixed = "sticky start-0 z-10 w-40 min-w-40 max-w-40 border-e border-line sm:w-60 sm:min-w-60 sm:max-w-60";
  return (
    <div
      role="region"
      aria-label={t("table.scroll")}
      tabIndex={0}
      className={cn(
        "relative overflow-x-auto rounded-lg border border-line bg-surface shadow-card transition-opacity",
        busy && "opacity-60",
      )}
    >
      <table aria-label={t("title")} className="w-full border-separate border-spacing-0 text-sm text-muted">
        <thead>
          <tr>
            <SortHeading
              name="sponsor_name"
              ordering={ordering}
              onSort={onSort}
              className={cn(heading, fixed, "z-20 text-start")}
            >
              {t("table.company")}
            </SortHeading>
            {columns.map((column) =>
              column.sort ? (
                <SortHeading
                  key={column.key}
                  name={column.sort}
                  ordering={ordering}
                  onSort={onSort}
                  className={cn(heading, column.numeric ? "text-end" : "text-start")}
                  numeric={column.numeric}
                >
                  {column.header}
                </SortHeading>
              ) : (
                <th key={column.key} scope="col" className={cn(heading, "px-3 text-start")}>
                  {column.header}
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {sponsors.map((sponsor) => (
            <tr key={sponsor.id} className="group">
              <th
                scope="row"
                className={cn(
                  fixed,
                  "border-b border-line bg-surface px-3 py-2.5 text-start align-top font-normal transition-colors group-last:border-b-0 group-hover:bg-canvas sm:ps-5",
                )}
              >
                <Link
                  href={`/finance/sponsors/${sponsor.id}`}
                  className="font-semibold break-words text-ink underline-offset-2 hover:text-racing hover:underline"
                >
                  <bdi>{sponsor.sponsor_name}</bdi>
                </Link>
                {sponsor.follow_up_due ? (
                  <span className="mt-1 block">
                    <Badge tone="warning">{t("followUpDue")}</Badge>
                  </span>
                ) : null}
              </th>
              {columns.map((column) => (
                <td
                  key={column.key}
                  className={cn(
                    "border-b border-line px-3 py-2.5 align-top transition-colors group-last:border-b-0 group-hover:bg-canvas",
                    column.numeric && "text-end",
                    column.className,
                  )}
                >
                  {column.cell(sponsor)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SortHeading({
  name,
  ordering,
  onSort,
  numeric,
  className,
  children,
}: {
  name: SortName;
  ordering: SponsorOrdering;
  onSort: (ordering: SponsorOrdering) => void;
  numeric?: boolean;
  className?: string;
  children: string;
}) {
  const direction = ordering === name ? "ascending" : ordering === `-${name}` ? "descending" : undefined;
  const Arrow = direction === "ascending" ? ArrowUp : direction === "descending" ? ArrowDown : ChevronsUpDown;
  // The highest value first: it is what one looks for.
  const next: SponsorOrdering =
    name === "value" ? (ordering === "-value" ? "value" : "-value") : ordering === name ? `-${name}` : name;
  return (
    <th scope="col" aria-sort={direction ?? "none"} className={className}>
      <button
        type="button"
        onClick={() => onSort(next)}
        className={cn(
          "inline-flex h-11 w-full items-center gap-1.5 px-3 hover:text-ink focus-visible:-outline-offset-2",
          numeric && "justify-end",
          name === "sponsor_name" && "sm:ps-5",
          direction && "text-navy",
        )}
      >
        {children}
        <Arrow className={cn("size-3.5 shrink-0", !direction && "text-subtle")} aria-hidden="true" />
      </button>
    </th>
  );
}
