"use client";

import {
  BedDouble,
  Bus,
  ClipboardList,
  Handshake,
  Megaphone,
  PiggyBank,
  Receipt,
  ReceiptText,
  ShoppingCart,
  Ticket,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { PageTabs } from "@/components/ui/page-tabs";
import { SelectField } from "@/components/ui/select-field";
import { useMe } from "@/features/auth/use-me";
import { cn } from "@/lib/utils";
import type { Budget, ExpenseCategory, FinanceSummary } from "./api";

const TABS = [
  { key: "budgets", href: "/finance", icon: PiggyBank, right: "budgets" },
  { key: "expenses", href: "/finance/expenses", icon: ReceiptText, right: "budgets" },
  { key: "sponsors", href: "/finance/sponsors", icon: Handshake, right: "sponsors" },
  { key: "plan", href: "/finance/plan", icon: ClipboardList, right: "plan" },
] as const;

/** The pages of the finance module, under its title: those the viewer may see. */
export function FinanceTabs({ current, summary }: { current: (typeof TABS)[number]["key"]; summary?: FinanceSummary }) {
  const t = useTranslations("Finance");
  const me = useMe();
  const canAccessPlan = Boolean(me.data?.capabilities?.can_access_finance);
  const shown = TABS.filter(
    ({ key, right }) =>
      key === current ||
      (right === "plan"
        ? canAccessPlan
        : !summary || (right === "budgets" ? summary.can_see_budgets : summary.can_see_sponsors)),
  );
  return (
    <PageTabs
      label={t("sections")}
      tabs={shown.map((tab) => ({ ...tab, label: t(`tabs.${tab.key}`) }))}
      current={current}
    />
  );
}

/** Amounts in dinars, written the way of the page's language (12 500 DA, ١٢ ٥٠٠ is avoided: latin digits). */
export function useMoney() {
  const t = useTranslations("Finance");
  const format = useFormatter();
  return (amount: string | number) =>
    t("money", {
      amount: format.number(Number(amount), { maximumFractionDigits: 2, numberingSystem: "latn" }),
    });
}

/** The budget years around `current` ("2026-2027"): the next one and the three before, newest first. */
export function yearsAround(current: string) {
  const first = Number(current.slice(0, 4));
  if (!first) {
    return [current];
  }
  return [1, 0, -1, -2, -3].map((shift) => `${first + shift}-${first + shift + 1}`);
}

export function YearSelect({
  value,
  current,
  onChange,
}: {
  value: string;
  current: string;
  onChange: (year: string) => void;
}) {
  const t = useTranslations("Finance");
  return (
    <SelectField label={t("year")} value={value} onChange={(event) => onChange(event.target.value)}>
      {yearsAround(current).map((year) => (
        <option key={year} value={year}>
          {year === current ? t("currentYear", { year }) : year}
        </option>
      ))}
    </SelectField>
  );
}

type Amounts = Pick<Budget, "allocated_amount" | "spent" | "committed">;

/** Spent then committed, in % of the allocation (0 when nothing is allocated). */
function shares({ allocated_amount, spent, committed }: Amounts) {
  const allocated = Number(allocated_amount);
  if (allocated <= 0) {
    return { spent: Number(spent) > 0 ? 100 : 0, committed: 0 };
  }
  const spentShare = Math.min(100, (Number(spent) / allocated) * 100);
  return { spent: spentShare, committed: Math.min(100 - spentShare, (Number(committed) / allocated) * 100) };
}

/** Figures that go together, side by side in one card; `children` go under them, in the same card (a bar). */
export function Figures({
  label,
  figures,
  children,
}: {
  label?: string;
  figures: { key: string; label: string; value: string; hint?: ReactNode; danger?: boolean }[];
  children?: ReactNode;
}) {
  return (
    <div className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
      <dl aria-label={label} className="grid grid-cols-2 gap-px bg-line lg:grid-cols-4">
        {figures.map(({ key, label: name, value, hint, danger }) => (
          <div key={key} className="min-w-0 bg-surface px-4 py-3.5 sm:px-5">
            <dt className="eyebrow">{name}</dt>
            <dd
              className={cn(
                // The Arabic letters are wider: a size less keeps the currency on the line.
                "mt-1.5 font-display text-2xl leading-none font-bold whitespace-nowrap tabular-nums xl:text-3xl rtl:text-lg xl:rtl:text-2xl",
                danger ? "text-racing-strong" : "text-navy",
              )}
            >
              {value}
            </dd>
            {hint ? <dd className="mt-1.5 text-xs text-muted">{hint}</dd> : null}
          </div>
        ))}
      </dl>
      {children ? <div className="border-t border-line px-4 py-4 sm:px-5">{children}</div> : null}
    </div>
  );
}

/**
 * How much of a budget is spent (dark) and committed by the orders in progress (light): red when the
 * expenses are above the allocation, orange orders when they will take it above. Not a progress: it may be red.
 */
export function BudgetBar({
  budget,
  withState = false,
  withLegend = false,
}: {
  budget: Amounts & Pick<Budget, "is_over" | "will_exceed">;
  /** Says "over" or "will be over" beside the percentage. */
  withState?: boolean;
  /** Says what the light part is, when there is one. */
  withLegend?: boolean;
}) {
  const t = useTranslations("Finance");
  const share = shares(budget);
  const percent =
    Number(budget.allocated_amount) > 0
      ? Math.round((Number(budget.spent) / Number(budget.allocated_amount)) * 100)
      : null;
  return (
    <div className="min-w-0 space-y-1.5">
      <div
        role="meter"
        aria-label={t("bar.label")}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(share.spent)}
        aria-valuetext={percent === null ? t("bar.nothingAllocated") : t("bar.spent", { percent: String(percent) })}
        className="segments flex h-2.5 overflow-hidden rounded-xs bg-line"
      >
        <div className={cn("h-full", budget.is_over ? "bg-racing" : "bg-navy")} style={{ width: `${share.spent}%` }} />
        <div
          className={cn("h-full", budget.will_exceed ? "bg-amber/60" : "bg-progress/45")}
          style={{ width: `${share.committed}%` }}
        />
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        <span>{percent === null ? t("bar.nothingAllocated") : t("bar.spent", { percent: String(percent) })}</span>
        {withState ? <BudgetStateBadge budget={budget} /> : null}
        {withLegend && Number(budget.committed) > 0 ? <span>{t("bar.committed")}</span> : null}
      </div>
    </div>
  );
}

/** "Over budget" when the expenses are above the allocation, "Will exceed" when the orders will take it above. */
export function BudgetStateBadge({ budget }: { budget: Pick<Budget, "is_over" | "will_exceed"> }) {
  const t = useTranslations("Finance");
  if (budget.is_over) {
    return <Badge tone="danger">{t("state.over")}</Badge>;
  }
  return budget.will_exceed ? <Badge tone="warning">{t("state.willExceed")}</Badge> : null;
}

export const CATEGORY_ICONS: Record<ExpenseCategory, LucideIcon> = {
  purchase: ShoppingCart,
  registration: Ticket,
  transport: Bus,
  accommodation: BedDouble,
  communication: Megaphone,
  tooling: Wrench,
  other: Receipt,
};

/** A day ("2026-10-15") in the page's language. */
export function useDay() {
  const format = useFormatter();
  return (day: string) =>
    format.dateTime(new Date(`${day}T12:00:00`), { dateStyle: "medium", numberingSystem: "latn" });
}
