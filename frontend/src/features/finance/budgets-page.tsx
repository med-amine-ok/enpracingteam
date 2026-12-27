"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Lock, PiggyBank, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonClassName } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useOrgUnits } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { createBudget, type Budget, type FinanceSummary } from "./api";
import { BudgetList } from "./budget-list";
import { PanelButtons, PanelFrame } from "./expense-row";
import { Figures, FinanceTabs, useMoney, YearSelect } from "./finance-parts";
import { refreshFinance, useBudgets, useFinanceSummary } from "./queries";

/** The budgets of a year the viewer sees, unit by unit (the units below under theirs), with their figures. */
export function BudgetsPage() {
  const t = useTranslations("Finance");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const summary = useFinanceSummary();
  const [chosen, setChosen] = useState("");
  const current = summary.data?.fiscal_year ?? "";
  const year = chosen || current;
  const canSee = summary.data?.can_see_budgets ?? false;
  const budgets = useBudgets(year, canSee);
  const [adding, setAdding] = useState(false);
  const manage = summary.data?.can_manage ?? false;

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("intro")}>
        {manage ? (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => setAdding(true)} disabled={adding}>
              <Plus className="size-4" aria-hidden="true" />
              {t("newBudget")}
            </Button>
            <Link href="/finance/expenses/new" className={buttonClassName("primary", "md")}>
              <Plus className="size-4" aria-hidden="true" />
              {t("newExpense")}
            </Link>
          </div>
        ) : null}
      </PageHeader>
      <FinanceTabs current="budgets" summary={summary.data} />

      {summary.isError ? (
        <Alert tone="error">{errorText(summary.error, tErrors)}</Alert>
      ) : summary.data && !canSee ? (
        <NoBudgets summary={summary.data} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-[minmax(0,16rem)_minmax(0,1fr)] sm:items-center">
            {current ? <YearSelect value={year} current={current} onChange={setChosen} /> : <div />}
            <Counters summary={summary.data} />
          </div>
          {adding ? <NewBudgetForm year={year} budgets={budgets.data ?? []} onClose={() => setAdding(false)} /> : null}
          {budgets.isError ? (
            <div className="space-y-3">
              <Alert tone="error">{errorText(budgets.error, tErrors)}</Alert>
              <Button variant="secondary" onClick={() => budgets.refetch()}>
                {t("retry")}
              </Button>
            </div>
          ) : !budgets.data ? (
            <div className="space-y-2" aria-hidden="true">
              {Array.from({ length: 3 }, (_, index) => (
                <div key={index} className="h-16 animate-pulse rounded-lg border border-line bg-surface" />
              ))}
            </div>
          ) : budgets.data.length === 0 ? (
            <EmptyState
              icon={<PiggyBank />}
              title={t("noBudgetYear", { year })}
              text={manage ? t("noBudgetYearManager") : undefined}
            />
          ) : (
            <>
              <Totals budgets={budgets.data} />
              <BudgetTree budgets={budgets.data} />
            </>
          )}
        </>
      )}
    </PageShell>
  );
}

/** For those who see no budget: who sees them, and the sponsors if they may see those. */
function NoBudgets({ summary }: { summary: FinanceSummary }) {
  const t = useTranslations("Finance");
  return (
    <EmptyState
      icon={<Lock />}
      title={t("noAccess.title")}
      text={t("noAccess.text")}
      action={
        summary.can_see_sponsors ? (
          <Link href="/finance/sponsors" className={buttonClassName("secondary", "sm")}>
            {t("noAccess.sponsors")}
          </Link>
        ) : null
      }
    />
  );
}

/** Budgets above their allocation, and expenses waiting for a budget (for those who see them all). */
function Counters({ summary }: { summary?: FinanceSummary }) {
  const t = useTranslations("Finance");
  if (!summary) {
    return null;
  }
  return (
    <div className="flex flex-wrap gap-2 sm:justify-end">
      {summary.over_budget > 0 ? (
        <Badge tone="danger" className="px-2.5 py-1">
          {t("overCount", { count: summary.over_budget })}
        </Badge>
      ) : null}
      {summary.to_impute ? (
        <Link href="/finance/expenses?view=to_impute" className="rounded hover:underline">
          <Badge tone="warning" className="px-2.5 py-1">
            {t("toImputeCount", { count: summary.to_impute })}
          </Badge>
        </Link>
      ) : null}
    </div>
  );
}

/** Allocated, spent, committed and left, for all the budgets shown (each unit has its own budget). */
function Totals({ budgets }: { budgets: Budget[] }) {
  const t = useTranslations("Finance");
  const money = useMoney();
  const sum = (field: "allocated_amount" | "spent" | "committed" | "remaining") =>
    budgets.reduce((total, budget) => total + Number(budget[field]), 0);
  const figures = [
    { key: "allocated", label: t("figures.allocated"), value: sum("allocated_amount") },
    { key: "spent", label: t("figures.spent"), value: sum("spent") },
    { key: "committed", label: t("figures.committed"), value: sum("committed"), hint: t("committedTitle") },
    { key: "remaining", label: t("figures.remaining"), value: sum("remaining") },
  ];
  return (
    <Figures figures={figures.map((figure) => ({ ...figure, value: money(figure.value), danger: figure.value < 0 }))} />
  );
}

/** Each budget under the nearest budget of a unit above its unit (the FS team, then its departments). */
function BudgetTree({ budgets }: { budgets: Budget[] }) {
  const t = useTranslations("Finance");
  const units = useOrgUnits();
  const ordered = useMemo(() => {
    const parents = new Map(units.data?.map((unit) => [unit.id, unit.parent ?? null]));
    const byUnit = new Map(budgets.map((budget) => [budget.org_unit.id, budget]));
    const above = (budget: Budget) => {
      let unit = budget.parent_unit_id;
      const seen = new Set<number>();
      while (unit !== null && unit !== undefined && !seen.has(unit)) {
        seen.add(unit);
        const found = byUnit.get(unit);
        if (found) {
          return found.id;
        }
        unit = parents.get(unit) ?? null;
      }
      return null;
    };
    const children = new Map<number | null, Budget[]>();
    for (const budget of budgets) {
      const parent = above(budget);
      children.set(parent, [...(children.get(parent) ?? []), budget]);
    }
    const rows: { budget: Budget; depth: number }[] = [];
    const visit = (parent: number | null, depth: number) => {
      for (const budget of (children.get(parent) ?? []).sort((a, b) =>
        a.org_unit.name.localeCompare(b.org_unit.name),
      )) {
        rows.push({ budget, depth });
        visit(budget.id, depth + 1);
      }
    };
    visit(null, 0);
    return rows;
  }, [budgets, units.data]);

  return (
    <section className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
      <BudgetList label={t("tabs.budgets")} rows={ordered} />
    </section>
  );
}

/** A new budget for a unit that has none this year: its amount and where the money comes from. */
function NewBudgetForm({ year, budgets, onClose }: { year: string; budgets: Budget[]; onClose: () => void }) {
  const t = useTranslations("Finance");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const units = useOrgUnits();
  const [unit, setUnit] = useState("");
  const [amount, setAmount] = useState("");
  const [notes, setNotes] = useState("");
  const taken = new Set(budgets.map((budget) => budget.org_unit.id));
  const choices = (units.data ?? [])
    .filter((option) => option.is_active && !taken.has(option.id))
    .sort((a, b) => a.name.localeCompare(b.name));
  const valid = unit !== "" && amount !== "" && Number(amount) >= 0;
  const create = useMutation({
    mutationFn: () =>
      createBudget({ org_unit: Number(unit), fiscal_year: year, allocated_amount: amount, notes: notes.trim() }),
    onSuccess: async () => {
      onClose();
      await refreshFinance(queryClient);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) {
      create.mutate();
    }
  }

  return (
    <PanelFrame card title={t("newBudgetTitle", { year })} onSubmit={submit}>
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField label={t("form.unit")} value={unit} onChange={(event) => setUnit(event.target.value)} autoFocus>
          <option value="">{t("form.chooseUnit")}</option>
          {choices.map((option) => (
            <option key={option.id} value={option.id}>
              {option.name}
            </option>
          ))}
        </SelectField>
        <TextField
          label={t("form.allocated")}
          type="number"
          min={0}
          step="1"
          inputMode="decimal"
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
        />
      </div>
      <TextArea
        label={t("form.notes")}
        rows={2}
        dir="auto"
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
        placeholder={t("form.notesPlaceholder")}
      />
      {create.isError ? <Alert tone="error">{errorText(create.error, tErrors)}</Alert> : null}
      <PanelButtons confirm={t("form.createBudget")} pending={create.isPending} disabled={!valid} onClose={onClose} />
    </PanelFrame>
  );
}
