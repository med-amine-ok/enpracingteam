"use client";

import { Plus, ReceiptText } from "lucide-react";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonClassName } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { SelectField } from "@/components/ui/select-field";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import type { ExpenseCategory, ExpenseFilters } from "./api";
import { MANUAL_CATEGORIES } from "./api";
import { ExpenseRow } from "./expense-row";
import { FinanceTabs, useMoney, YearSelect } from "./finance-parts";
import { useExpenses, useFinanceSummary } from "./queries";

type View = "all" | "purchase" | "manual" | "to_impute";

/** Every expense the viewer sees, the latest first; those waiting for a budget for the managers. */
export function ExpensesPage() {
  const t = useTranslations("Finance");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const money = useMoney();
  const params = useSearchParams();
  const summary = useFinanceSummary();
  const [view, setView] = useState<View>(params.get("view") === "to_impute" ? "to_impute" : "all");
  const [chosen, setChosen] = useState("");
  const [category, setCategory] = useState<ExpenseCategory | "">("");
  const current = summary.data?.fiscal_year ?? "";
  const year = chosen || current;
  const canSee = summary.data?.can_see_budgets ?? false;
  const manage = summary.data?.can_manage ?? false;

  const filters: ExpenseFilters =
    view === "to_impute"
      ? { to_impute: true }
      : { year, ...(view === "all" ? {} : { source: view }), ...(category ? { category } : {}) };
  const expenses = useExpenses(filters, canSee && (view === "to_impute" || !!year));
  const total = expenses.data?.reduce((sum, expense) => sum + Number(expense.amount), 0) ?? 0;

  const views: { value: View; label: string }[] = [
    { value: "all", label: t("views.all") },
    { value: "purchase", label: t("views.purchase") },
    { value: "manual", label: t("views.manual") },
  ];
  if (summary.data?.can_see_all) {
    views.push({
      value: "to_impute",
      label: t("views.toImpute", { count: summary.data.to_impute ?? 0 }),
    });
  }

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("expensesPageTitle")} description={t("expensesIntro")}>
        {manage ? (
          <Link href="/finance/expenses/new" className={buttonClassName("primary", "md")}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newExpense")}
          </Link>
        ) : null}
      </PageHeader>
      <FinanceTabs current="expenses" summary={summary.data} />

      {summary.isError ? (
        <Alert tone="error">{errorText(summary.error, tErrors)}</Alert>
      ) : summary.data && !canSee ? (
        <Alert tone="info">{t("noAccess.text")}</Alert>
      ) : (
        <>
          <div className="flex flex-wrap items-end gap-3">
            <Segmented label={t("views.label")} value={view} onChange={setView} options={views} />
            {view === "to_impute" ? (
              <p className="basis-full text-sm text-muted">{t("toImputeIntro")}</p>
            ) : (
              <div className="grid min-w-0 flex-1 basis-72 grid-cols-2 gap-3 sm:max-w-lg">
                {current ? <YearSelect value={year} current={current} onChange={setChosen} /> : <div />}
                <SelectField
                  label={t("form.category")}
                  value={category}
                  onChange={(event) => setCategory(event.target.value as ExpenseCategory | "")}
                >
                  <option value="">{t("allCategories")}</option>
                  {(["purchase", ...MANUAL_CATEGORIES] as ExpenseCategory[]).map((value) => (
                    <option key={value} value={value}>
                      {t(`category.${value}`)}
                    </option>
                  ))}
                </SelectField>
              </div>
            )}
          </div>

          {expenses.isError ? (
            <div className="space-y-3">
              <Alert tone="error">{errorText(expenses.error, tErrors)}</Alert>
              <Button variant="secondary" onClick={() => expenses.refetch()}>
                {t("retry")}
              </Button>
            </div>
          ) : !expenses.data ? (
            <div className="space-y-2" aria-hidden="true">
              {Array.from({ length: 4 }, (_, index) => (
                <div key={index} className="h-16 animate-pulse rounded-lg border border-line bg-surface" />
              ))}
            </div>
          ) : expenses.data.length === 0 ? (
            <EmptyState icon={<ReceiptText />} title={view === "to_impute" ? t("noneToImpute") : t("noExpense")} />
          ) : (
            <section className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
              <p className="border-b border-line bg-canvas px-4 py-3 text-sm font-semibold text-ink tabular-nums sm:px-5">
                {t("journalTotal", { count: expenses.data.length, total: money(total) })}
              </p>
              <ul className="divide-y divide-line">
                {expenses.data.map((expense) => (
                  <ExpenseRow key={expense.id} expense={expense} manage={manage} />
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </PageShell>
  );
}
