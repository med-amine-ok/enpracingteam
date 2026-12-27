"use client";

import { ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { UnitMark } from "@/components/ui/unit-mark";
import { useUnitLivery } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import type { Budget } from "./api";
import { BudgetBar, useMoney } from "./finance-parts";

/** The columns of the list, from the place of a large screen. */
const COLUMNS =
  "@4xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1.2fr)_repeat(4,6.25rem)_1rem] @4xl:items-center @4xl:gap-x-4";

/** Budgets one under the other, their figures lined up; `depth`: how far under the others its unit is. */
export function BudgetList({ label, rows }: { label: string; rows: { budget: Budget; depth: number }[] }) {
  const t = useTranslations("Finance");
  return (
    <div className="@container">
      <div
        aria-hidden="true"
        className={cn(
          "hidden border-b border-line bg-canvas px-5 py-3 text-xs font-semibold text-muted @4xl:grid",
          COLUMNS,
        )}
      >
        <span>{t("form.unit")}</span>
        <span>{t("bar.label")}</span>
        <span className="text-end">{t("figures.allocated")}</span>
        <span className="text-end">{t("figures.spent")}</span>
        <span className="text-end">{t("figures.committed")}</span>
        <span className="text-end">{t("figures.remaining")}</span>
        <span />
      </div>
      <ul aria-label={label} className="divide-y divide-line">
        {rows.map(({ budget, depth }) => (
          <BudgetRow key={budget.id} budget={budget} depth={depth} />
        ))}
      </ul>
      {rows.some(({ budget }) => Number(budget.committed) > 0) ? (
        <p className="border-t border-line px-4 py-3 text-xs text-muted sm:px-5">{t("bar.committed")}</p>
      ) : null}
    </div>
  );
}

function BudgetRow({ budget, depth }: { budget: Budget; depth: number }) {
  const t = useTranslations("Finance");
  const money = useMoney();
  const liveryOf = useUnitLivery();
  const { name, code, type } = budget.org_unit;
  const over = Number(budget.remaining) < 0;
  const figures = [
    { key: "allocated", value: budget.allocated_amount },
    { key: "spent", value: budget.spent },
    { key: "committed", value: budget.committed },
    { key: "remaining", value: budget.remaining },
  ];
  return (
    <li
      className={cn(
        "relative grid gap-x-5 gap-y-2.5 px-4 py-3.5 transition-colors hover:bg-canvas sm:px-5",
        "@xl:grid-cols-[minmax(0,1fr)_minmax(0,16rem)] @xl:items-center",
        COLUMNS,
      )}
    >
      <div className="min-w-0 space-y-1" style={{ paddingInlineStart: `${depth * 1.25}rem` }}>
        {/* The whole row opens the budget (the link covers it). */}
        <UnitMark color={liveryOf(code, type).color}>
          <Link
            href={`/finance/budgets/${budget.id}`}
            className="text-sm font-semibold break-words text-navy after:absolute after:inset-0 hover:text-racing"
          >
            {name}
          </Link>
        </UnitMark>
        {/* On a large screen the columns say it; the sentence is then for screen readers. */}
        <p className="ps-[0.8125rem] text-sm text-muted @4xl:sr-only">
          {t("row.spentOf", { spent: money(budget.spent), allocated: money(budget.allocated_amount) })}
          {" · "}
          <span className={cn("whitespace-nowrap", over && "font-semibold text-racing-strong")}>
            {t("row.left", { left: money(budget.remaining) })}
          </span>
        </p>
      </div>
      <BudgetBar budget={budget} withState />
      {figures.map(({ key, value }) => (
        <span
          key={key}
          aria-hidden="true"
          className={cn(
            "hidden text-end font-display text-base font-bold whitespace-nowrap tabular-nums @4xl:block",
            key === "remaining" && over ? "text-racing-strong" : "text-navy",
          )}
        >
          {money(value)}
        </span>
      ))}
      <ChevronRight className="hidden size-4 text-subtle @4xl:block rtl:rotate-180" aria-hidden="true" />
    </li>
  );
}
