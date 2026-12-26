"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { changeBudget, type BudgetDetail } from "./api";
import { BudgetList } from "./budget-list";
import { ExpenseRow, PanelButtons, PanelFrame } from "./expense-row";
import { BudgetBar, BudgetStateBadge, Figures, useDay, useMoney } from "./finance-parts";
import { financeKeys, refreshFinance, useBudget, useFinanceSummary } from "./queries";

/** A budget: its figures, the budgets of the units below it, the orders in progress and the expenses. */
export function BudgetView() {
  const t = useTranslations("Finance");
  const tErrors = useTranslations("Errors");
  const { id } = useParams<{ id: string }>();
  const budget = useBudget(Number(id));
  const summary = useFinanceSummary();
  const manage = summary.data?.can_manage ?? false;

  if (budget.isError) {
    return (
      <PageShell>
        <BackLink href="/finance">{t("title")}</BackLink>
        <Alert tone="error">{errorText(budget.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!budget.data) {
    return (
      <PageShell>
        <BackLink href="/finance">{t("title")}</BackLink>
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      </PageShell>
    );
  }
  const data = budget.data;
  return (
    <PageShell>
      <BackLink href="/finance">{t("title")}</BackLink>
      <Summary budget={data} manage={manage} />
      {data.children.length > 0 ? <Below budget={data} /> : null}
      {data.committed_orders.length > 0 ? <Committed budget={data} /> : null}
      <Card
        flush
        title={t("expensesTitle")}
        action={
          manage ? (
            <Link href={`/finance/expenses/new?budget=${data.id}`} className={buttonClassName("secondary", "sm")}>
              <Plus className="size-4" aria-hidden="true" />
              {t("newExpense")}
            </Link>
          ) : null
        }
      >
        {data.expenses.length === 0 ? (
          <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noExpense")}</p>
        ) : (
          <ul className="divide-y divide-line">
            {data.expenses.map((expense) => (
              <ExpenseRow key={expense.id} expense={expense} manage={manage} showBudget={false} />
            ))}
          </ul>
        )}
      </Card>
    </PageShell>
  );
}

function Summary({ budget, manage }: { budget: BudgetDetail; manage: boolean }) {
  const t = useTranslations("Finance");
  const money = useMoney();
  const [editing, setEditing] = useState(false);
  const figures = [
    { key: "allocated", label: t("figures.allocated"), value: budget.allocated_amount },
    { key: "spent", label: t("figures.spent"), value: budget.spent },
    { key: "committed", label: t("figures.committed"), value: budget.committed },
    { key: "remaining", label: t("figures.remaining"), value: budget.remaining },
  ];
  return (
    <section className="space-y-5">
      <PageHeader
        eyebrow={t("title")}
        title={<bdi className="block break-words rtl:text-right">{budget.org_unit.name}</bdi>}
      >
        {manage && !editing ? (
          <Button variant="secondary" onClick={() => setEditing(true)}>
            <Pencil className="size-4" aria-hidden="true" />
            {t("actions.editBudget")}
          </Button>
        ) : null}
      </PageHeader>
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="info">{t("yearBadge", { year: budget.fiscal_year })}</Badge>
          <BudgetStateBadge budget={budget} />
        </div>
        {budget.notes ? (
          <p dir="auto" className="max-w-3xl text-sm whitespace-pre-line text-muted rtl:text-right">
            {budget.notes}
          </p>
        ) : null}
      </div>
      {editing ? <EditBudgetForm budget={budget} onClose={() => setEditing(false)} /> : null}
      <Figures
        figures={figures.map((figure) => ({
          ...figure,
          value: money(figure.value),
          danger: Number(figure.value) < 0,
        }))}
      >
        <BudgetBar budget={budget} withLegend />
      </Figures>
    </section>
  );
}

/** The budgets of the units below, and the total with them. */
function Below({ budget }: { budget: BudgetDetail }) {
  const t = useTranslations("Finance");
  const money = useMoney();
  const total = budget.with_children;
  return (
    <Card
      flush
      title={t("below.title")}
      description={t("below.total", {
        spent: money(total.spent),
        allocated: money(total.allocated_amount),
        left: money(total.remaining),
      })}
    >
      <BudgetList label={t("below.title")} rows={budget.children.map((child) => ({ budget: child, depth: 0 }))} />
    </Card>
  );
}

/** The orders in progress counted on this budget until they are delivered. */
function Committed({ budget }: { budget: BudgetDetail }) {
  const t = useTranslations("Finance");
  const money = useMoney();
  const day = useDay();
  return (
    <Card flush title={t("committedTitle")} description={t("committedIntro")}>
      <ul className="divide-y divide-line">
        {budget.committed_orders.map((order) => (
          <li key={order.purchase_request_id} className="flex items-start gap-4 px-4 py-3.5 text-sm sm:px-5">
            <div className="min-w-0 flex-1">
              <Link
                href={`/purchasing/requests/${order.purchase_request_id}`}
                className="font-semibold break-words text-navy hover:text-racing"
              >
                <bdi>{order.part}</bdi>
              </Link>
              <p className="text-muted">
                <bdi>{order.supplier}</bdi>
                {order.ordered_at ? <> · {t("orderedOn", { date: day(order.ordered_at) })}</> : null}
              </p>
            </div>
            <p className="shrink-0 font-display text-lg leading-tight font-bold text-navy tabular-nums">
              {money(order.total_dzd)}
            </p>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function EditBudgetForm({ budget, onClose }: { budget: BudgetDetail; onClose: () => void }) {
  const t = useTranslations("Finance");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [amount, setAmount] = useState(String(Number(budget.allocated_amount)));
  const [notes, setNotes] = useState(budget.notes);
  const valid = amount !== "" && Number(amount) >= 0;
  const save = useMutation({
    mutationFn: () => changeBudget(budget.id, { allocated_amount: amount, notes: notes.trim() }),
    onSuccess: async (saved) => {
      queryClient.setQueryData(financeKeys.budget(saved.id), saved);
      onClose();
      await refreshFinance(queryClient);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) {
      save.mutate();
    }
  }

  return (
    <PanelFrame card title={t("editBudgetTitle")} onSubmit={submit}>
      <TextField
        label={t("form.allocated")}
        type="number"
        min={0}
        step="1"
        inputMode="decimal"
        value={amount}
        onChange={(event) => setAmount(event.target.value)}
        autoFocus
      />
      <TextArea
        label={t("form.notes")}
        rows={2}
        dir="auto"
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
      />
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <PanelButtons confirm={t("edit.confirm")} pending={save.isPending} disabled={!valid} onClose={onClose} />
    </PanelFrame>
  );
}
