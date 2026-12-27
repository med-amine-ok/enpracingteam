"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField } from "@/components/ui/select-field";
import { PurchaseStatusBadge } from "@/features/purchasing/badges";
import { Fact } from "@/features/workflow/summary-card";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { useMoney } from "../finance-parts";
import { useFinanceSummary } from "../queries";
import { putPurchaseOnLine, type BudgetItem, type PlanLineChoice, type PurchasesWithoutLine } from "./api";
import { refreshPlan, usePurchasePlan, usePurchasesWithoutLine } from "./queries";

/** Under a line of the plan: the purchases on it, folded. */
export function LinePurchases({ item }: { item: BudgetItem }) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  if (item.purchases.length === 0) {
    return null;
  }
  return (
    <details className="text-xs">
      <summary className="cursor-pointer font-medium text-navy hover:text-racing">
        {t("purchases.onLine", { count: item.purchases.length })}
      </summary>
      <ul className="mt-1.5 space-y-1.5 border-s-2 border-line ps-3">
        {item.purchases.map((purchase) => (
          <li key={purchase.id} className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <Link
              href={`/purchasing/requests/${purchase.id}`}
              className="text-ink underline-offset-2 hover:text-racing hover:underline"
            >
              <bdi>{purchase.part}</bdi> × {purchase.quantity}
            </Link>
            <PurchaseStatusBadge status={purchase.status} />
            <PurchaseCost purchase={purchase} money={money} />
          </li>
        ))}
      </ul>
    </details>
  );
}

function PurchaseCost({
  purchase,
  money,
}: {
  purchase: Pick<BudgetItem["purchases"][number], "status" | "ordered" | "paid" | "priced">;
  money: (amount: number) => string;
}) {
  const t = useTranslations("FinancePlan");
  const cost = Number(purchase.ordered) + Number(purchase.paid);
  if (!purchase.priced) {
    return <span className="text-warning">{t("purchases.noPrice")}</span>;
  }
  // Delivered before Finance existed, or its expense was cancelled.
  if (purchase.status === "livre" && cost === 0) {
    return <span className="text-warning">{t("purchases.noExpense")}</span>;
  }
  return cost > 0 ? <span className="whitespace-nowrap text-muted tabular-nums">{money(cost)}</span> : null;
}

/** The lines to choose from, block by block. */
function LineOptions({ options }: { options: PlanLineChoice[] }) {
  const groups = new Map<string, PlanLineChoice[]>();
  for (const line of options) {
    const group = `${line.block_name} · ${line.season}`;
    groups.set(group, [...(groups.get(group) ?? []), line]);
  }
  return [...groups].map(([group, lines]) => (
    <optgroup key={group} label={group}>
      {lines.map((line) => (
        <option key={line.id} value={line.id}>
          {line.category} · {line.name}
        </option>
      ))}
    </optgroup>
  ));
}

const FIRST = 5;

/** The purchases of the season on no line of its plan: the plan does not count them until a line is chosen. */
export function PurchasesWithoutLineCard({ season }: { season: number }) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  const found = usePurchasesWithoutLine(season);
  const [all, setAll] = useState(false);
  if (!found.data || found.data.count === 0) {
    return null;
  }
  const { count, amount, results, can_change: canChange, options } = found.data;
  if (!canChange || options.length === 0) {
    return <Alert tone="info">{t("purchases.notCounted", { count, amount: money(amount) })}</Alert>;
  }
  const shown = all ? results : results.slice(0, FIRST);
  return (
    <Card
      flush
      title={t("purchases.withoutLine")}
      badge={<Badge tone="warning">{count}</Badge>}
      description={t("purchases.withoutLineHint", { amount: money(amount) })}
    >
      <ul className="divide-y divide-line">
        {shown.map((purchase) => (
          <PurchaseToPlace key={purchase.id} purchase={purchase} options={options} />
        ))}
      </ul>
      {results.length > FIRST ? (
        <div className="border-t border-line px-2 py-1.5">
          <Button variant="ghost" size="sm" onClick={() => setAll(!all)}>
            {all ? t("purchases.showLess") : t("purchases.showAll", { count: results.length })}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}

function PurchaseToPlace({
  purchase,
  options,
}: {
  purchase: PurchasesWithoutLine["results"][number];
  options: PlanLineChoice[];
}) {
  const t = useTranslations("FinancePlan");
  const tErrors = useTranslations("Errors");
  const money = useMoney();
  const queryClient = useQueryClient();
  const put = useMutation({
    mutationFn: (line: number) => putPurchaseOnLine(purchase.id, line),
    onSuccess: () => refreshPlan(queryClient),
  });
  return (
    <li className="grid items-center gap-x-5 gap-y-2 px-4 py-3 text-sm sm:px-5 md:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
      <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
        <Link href={`/purchasing/requests/${purchase.id}`} className="font-medium text-ink hover:text-racing">
          <bdi className="break-words">{purchase.part}</bdi> × {purchase.quantity}
        </Link>
        <PurchaseStatusBadge status={purchase.status} />
        <PurchaseCost purchase={purchase} money={money} />
      </div>
      <div className="[&_label]:sr-only">
        <SelectField
          label={t("purchases.lineOf", { part: purchase.part })}
          value={put.variables && put.isPending ? String(put.variables) : ""}
          disabled={put.isPending}
          onChange={(event) => {
            if (event.target.value) {
              put.mutate(Number(event.target.value));
            }
          }}
        >
          <option value="">{t("purchases.choose")}</option>
          <LineOptions options={options} />
        </SelectField>
      </div>
      {put.isError ? (
        <Alert tone="error" className="md:col-span-2">
          {errorText(put.error, tErrors)}
        </Alert>
      ) : null}
    </li>
  );
}

/** On the page of a purchase: the line of the plan it uses, and what that line has left. For those who see the plan. */
export function PurchasePlanCard({ purchaseId }: { purchaseId: number }) {
  const t = useTranslations("FinancePlan");
  const tErrors = useTranslations("Errors");
  const money = useMoney();
  const queryClient = useQueryClient();
  const summary = useFinanceSummary();
  const plan = usePurchasePlan(purchaseId, summary.data?.can_see_plan ?? false);
  const [choosing, setChoosing] = useState(false);
  const put = useMutation({
    mutationFn: (line: number | null) => putPurchaseOnLine(purchaseId, line),
    onSuccess: async () => {
      setChoosing(false);
      await refreshPlan(queryClient);
    },
  });
  if (!plan.data) {
    return null;
  }
  const { line, is_elsewhere: elsewhere, can_change: canChange, options } = plan.data;
  if (!line && !elsewhere && (!canChange || options.length === 0)) {
    return null;
  }
  const over = line ? Number(line.left) < 0 : false;
  return (
    <Card
      title={t("purchases.card")}
      description={line ? undefined : t(elsewhere ? "purchases.elsewhere" : "purchases.cardHint")}
      action={
        canChange && !choosing ? (
          <Button variant="secondary" size="sm" onClick={() => setChoosing(true)}>
            {line ? t("purchases.change") : t("purchases.choose")}
          </Button>
        ) : null
      }
    >
      <div className="space-y-4">
        {line ? (
          <>
            <div className="min-w-0">
              <Link href="/finance/plan" className="font-semibold text-ink hover:text-racing">
                <bdi className="break-words">{line.name}</bdi>
              </Link>
              <p className="text-xs text-muted">
                {[line.category, line.block_name, line.season].filter(Boolean).join(" · ")}
              </p>
            </div>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-4">
              <Fact label={t("table.planned")}>{money(line.planned)}</Fact>
              <Fact label={t("table.ordered")}>{money(line.ordered)}</Fact>
              <Fact label={t("table.paid")}>{money(line.paid)}</Fact>
              <Fact label={t("table.left")}>
                <span className={over ? "font-bold text-racing-strong" : undefined}>{money(line.left)}</span>
              </Fact>
            </dl>
            {over ? <Alert tone="error">{t("purchases.over")}</Alert> : null}
          </>
        ) : null}
        {choosing ? (
          <div className="space-y-3">
            <SelectField
              label={t("purchases.card")}
              value={line ? String(line.id) : ""}
              disabled={put.isPending}
              onChange={(event) => put.mutate(event.target.value ? Number(event.target.value) : null)}
            >
              <option value="">{line ? t("purchases.none") : t("purchases.choose")}</option>
              <LineOptions options={options} />
            </SelectField>
            <Button variant="ghost" size="sm" onClick={() => setChoosing(false)}>
              {t("form.cancel")}
            </Button>
          </div>
        ) : null}
        {put.isError ? <Alert tone="error">{errorText(put.error, tErrors)}</Alert> : null}
      </div>
    </Card>
  );
}
