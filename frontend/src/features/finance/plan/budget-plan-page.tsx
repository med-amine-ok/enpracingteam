"use client";

/* eslint-disable @next/next/no-img-element -- Photos stream from the authenticated Django API endpoint or external spreadsheet URLs. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  ClipboardList,
  ImageIcon,
  Layers,
  Pencil,
  Percent,
  Plus,
  Search,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { FinanceTabs, useMoney } from "@/features/finance/finance-parts";
import { useFinanceSummary } from "@/features/finance/queries";
import { useMe } from "@/features/auth/use-me";
import { ApiError } from "@/lib/api/errors";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  BUDGET_PRIORITIES,
  BUDGET_STATUSES,
  ROV_SUB_BLOCKS,
  deletePlanItem,
  resolvePlanPhotoSrc,
  updatePlanBlock,
  type BudgetBlock,
  type BudgetBlockSummary,
  type BudgetItem,
  type BudgetPlanItemFilters,
  type BudgetPlanSummary,
  type BudgetPriority,
  type BudgetSponsorshipStatus,
  type BudgetSubBlock,
} from "./api";
import { BudgetItemForm } from "./budget-item-form";
import { refreshPlan, usePlanBlocks, usePlanItems, usePlanSummary } from "./queries";

function statusTone(status: string): "success" | "warning" | "danger" | "neutral" | "info" {
  if (status === "secured" || status === "secured_file") {
    return "success";
  }
  if (status === "estimate" || status === "to_confirm") {
    return "warning";
  }
  if (status === "to_build") {
    return "info";
  }
  return "neutral";
}

/**
 * 2027 Procurement Budget Planner (Formula Student IC & EV + MATE ROV + 15% contingency).
 * Visible read-only to all authenticated members (D-5); editable by Treasurer, Club/Tech Admins, Dept Heads & PMs.
 */
export function BudgetPlanPage() {
  const t = useTranslations("FinancePlan");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();

  const me = useMe();
  const canAccessPlan = Boolean(me.data?.capabilities?.can_access_finance);
  const financeSummary = useFinanceSummary();
  const planSummaryQuery = usePlanSummary(canAccessPlan);
  const blocksQuery = usePlanBlocks(canAccessPlan);

  const [blockFilter, setBlockFilter] = useState("");
  const [subBlockFilter, setSubBlockFilter] = useState<BudgetSubBlock | "">("");
  const [priorityFilter, setPriorityFilter] = useState<BudgetPriority | "">("");
  const [statusFilter, setStatusFilter] = useState<BudgetSponsorshipStatus | "">("");
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search).trim();

  const [adding, setAdding] = useState(false);
  const [editingItem, setEditingItem] = useState<BudgetItem | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const filters: BudgetPlanItemFilters = {
    ...(blockFilter ? { block: blockFilter } : {}),
    ...(subBlockFilter ? { sub_block: subBlockFilter } : {}),
    ...(priorityFilter ? { priority: priorityFilter } : {}),
    ...(statusFilter ? { status: statusFilter } : {}),
    ...(deferredSearch ? { search: deferredSearch } : {}),
  };
  const itemsQuery = usePlanItems(filters, canAccessPlan);

  const summary: BudgetPlanSummary | undefined = itemsQuery.data?.summary ?? planSummaryQuery.data;
  const canEdit = summary?.can_edit ?? false;
  const blocks = blocksQuery.data?.results ?? [];
  const isForbidden =
    (me.isFetched && !canAccessPlan) ||
    (planSummaryQuery.error instanceof ApiError && planSummaryQuery.error.status === 403);

  const removeMutation = useMutation({
    mutationFn: (id: number) => deletePlanItem(id),
    onSuccess: async () => {
      setConfirmDeleteId(null);
      await refreshPlan(queryClient);
    },
  });

  const rovBlockSummary = summary?.blocks_by_code?.mate_rov;
  const showContingencyRow =
    rovBlockSummary?.contingency_line &&
    (!blockFilter || blockFilter === "mate_rov") &&
    !subBlockFilter &&
    !deferredSearch &&
    (!priorityFilter || rovBlockSummary.contingency_line.priority === priorityFilter) &&
    (!statusFilter || rovBlockSummary.contingency_line.status === statusFilter);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("intro")}>
        {canEdit && !adding ? (
          <Button
            onClick={() => {
              setEditingItem(null);
              setAdding(true);
            }}
          >
            <Plus className="size-4" aria-hidden="true" />
            {t("addItem")}
          </Button>
        ) : null}
      </PageHeader>
      <FinanceTabs current="plan" summary={financeSummary.data} />

      {isForbidden ? (
        <Alert tone="info">{errorText(new ApiError(403, ""), tErrors)}</Alert>
      ) : planSummaryQuery.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(planSummaryQuery.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => planSummaryQuery.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : summary ? (
        <>
          <KpiStrip summary={summary} />
          <BlockCards summary={summary} blocks={blocks} canEdit={canEdit} />
        </>
      ) : (
        <div className="grid gap-4 sm:grid-cols-4" aria-hidden="true">
          {Array.from({ length: 4 }, (_, idx) => (
            <div key={idx} className="h-24 animate-pulse rounded-xl border border-line bg-surface" />
          ))}
        </div>
      )}

      {canEdit && (adding || editingItem) ? (
        <BudgetItemForm
          blocks={blocks}
          item={editingItem ?? undefined}
          defaultBlock={blockFilter || undefined}
          onClose={() => {
            setAdding(false);
            setEditingItem(null);
          }}
        />
      ) : null}

      <section className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <TextField
            label={t("filters.search")}
            type="search"
            icon={<Search />}
            placeholder={t("filters.searchPlaceholder")}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <SelectField
            label={t("filters.block")}
            value={blockFilter}
            onChange={(event) => {
              const next = event.target.value;
              setBlockFilter(next);
              if (next && next !== "mate_rov") {
                setSubBlockFilter("");
              }
            }}
          >
            <option value="">{t("filters.allBlocks")}</option>
            {(summary?.blocks ?? []).map((b) => (
              <option key={b.code} value={b.code}>
                {b.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("filters.subBlock")}
            value={subBlockFilter}
            disabled={Boolean(blockFilter && blockFilter !== "mate_rov")}
            onChange={(event) => setSubBlockFilter(event.target.value as BudgetSubBlock | "")}
          >
            <option value="">{t("filters.allSubBlocks")}</option>
            {ROV_SUB_BLOCKS.map((sb) => (
              <option key={sb} value={sb}>
                {t(`subBlock.${sb}`)}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("filters.priority")}
            value={priorityFilter}
            onChange={(event) => setPriorityFilter(event.target.value as BudgetPriority | "")}
          >
            <option value="">{t("filters.allPriorities")}</option>
            {BUDGET_PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("filters.status")}
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value as BudgetSponsorshipStatus | "")}
          >
            <option value="">{t("filters.allStatuses")}</option>
            {BUDGET_STATUSES.map((st) => (
              <option key={st} value={st}>
                {t(`status.${st}`)}
              </option>
            ))}
          </SelectField>
        </div>

        {removeMutation.isError ? <Alert tone="error">{errorText(removeMutation.error, tErrors)}</Alert> : null}

        {itemsQuery.isError ? (
          <div className="space-y-3">
            <Alert tone="error">{errorText(itemsQuery.error, tErrors)}</Alert>
            <Button variant="secondary" onClick={() => itemsQuery.refetch()}>
              {t("retry")}
            </Button>
          </div>
        ) : !itemsQuery.data ? (
          <div className="space-y-2" aria-hidden="true">
            {Array.from({ length: 5 }, (_, idx) => (
              <div key={idx} className="h-14 animate-pulse rounded-xl border border-line bg-surface" />
            ))}
          </div>
        ) : itemsQuery.data.results.length === 0 && !showContingencyRow ? (
          <div className="grid place-items-center gap-3 rounded-xl border border-dashed border-line px-6 py-14 text-center">
            <ClipboardList className="size-8 text-muted" aria-hidden="true" />
            <p className="font-medium text-ink">{Object.keys(filters).length > 0 ? t("emptyFiltered") : t("empty")}</p>
          </div>
        ) : (
          <div className="space-y-2">
            <p className="text-sm text-muted" aria-live="polite">
              {t("itemCount", {
                count: itemsQuery.data.results.length,
                shown: String(itemsQuery.data.results.length),
              })}
            </p>
            <div className="overflow-x-auto rounded-xl border border-line bg-surface shadow-card">
              <table className="w-full border-collapse text-start text-sm">
                <thead className="border-b border-line bg-canvas text-xs font-semibold tracking-wider text-muted uppercase">
                  <tr>
                    <th className="px-4 py-3 text-start">{t("table.item")}</th>
                    <th className="px-3 py-3 text-start">{t("table.supplier")}</th>
                    <th className="px-3 py-3 text-end">{t("table.costBreakdown")}</th>
                    <th className="px-3 py-3 text-end">{t("table.total")}</th>
                    <th className="px-3 py-3 text-start">{t("table.priority")}</th>
                    <th className="px-3 py-3 text-start">{t("table.status")}</th>
                    {canEdit ? <th className="px-4 py-3 text-end">{t("table.actions")}</th> : null}
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {itemsQuery.data.results.map((item) => (
                    <BudgetItemRow
                      key={item.id}
                      item={item}
                      canEdit={canEdit}
                      confirmDelete={confirmDeleteId === item.id}
                      deleting={removeMutation.isPending && removeMutation.variables === item.id}
                      onEdit={() => {
                        setAdding(false);
                        setEditingItem(item);
                      }}
                      onAskDelete={() => setConfirmDeleteId(item.id)}
                      onCancelDelete={() => setConfirmDeleteId(null)}
                      onConfirmDelete={() => removeMutation.mutate(item.id)}
                    />
                  ))}
                  {showContingencyRow && rovBlockSummary?.contingency_line ? (
                    <ContingencyRow line={rovBlockSummary.contingency_line} colSpanActions={canEdit} />
                  ) : null}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

function KpiStrip({ summary }: { summary: BudgetPlanSummary }) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  const securedPct = Math.min(100, Math.max(0, Number(summary.secured_percentage) || 0));
  const rovRatePct = Math.round((Number(summary.rov_contingency_rate) || 0) * 100);

  return (
    <section aria-label={t("kpi.label")} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
        <p className="text-xs font-semibold tracking-wider text-muted uppercase">{t("kpi.grandTotal")}</p>
        <p className="mt-1 text-2xl font-semibold text-ink tabular-nums" dir="ltr">
          {money(summary.grand_total)}
        </p>
        <p className="mt-1 text-xs text-muted">
          {t("itemCount", { count: summary.item_count, shown: String(summary.item_count) })}
        </p>
      </div>

      <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
        <p className="text-xs font-semibold tracking-wider text-muted uppercase">{t("kpi.fsTotal")}</p>
        <p className="mt-1 text-2xl font-semibold text-ink tabular-nums" dir="ltr">
          {money(summary.fs_total)}
        </p>
        <p className="mt-1 text-xs text-muted">{t("kpi.fsSubtitle")}</p>
      </div>

      <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
        <p className="text-xs font-semibold tracking-wider text-muted uppercase">{t("kpi.rovTotal")}</p>
        <p className="mt-1 text-2xl font-semibold text-ink tabular-nums" dir="ltr">
          {money(summary.rov_total)}
        </p>
        <p className="mt-1 text-xs text-muted">
          {t("kpi.rovSubtitle", {
            base: money(summary.rov_items_total),
            rate: String(rovRatePct),
            contingency: money(summary.rov_contingency_amount),
          })}
        </p>
      </div>

      <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-semibold tracking-wider text-muted uppercase">{t("kpi.secured")}</p>
          <span className="inline-flex items-center gap-1 text-xs font-semibold text-success tabular-nums">
            <CheckCircle2 className="size-3.5" aria-hidden="true" />
            {summary.secured_percentage}%
          </span>
        </div>
        <p className="mt-1 text-2xl font-semibold text-ink tabular-nums" dir="ltr">
          {money(summary.secured_amount)}
        </p>
        <div
          role="meter"
          aria-label={t("kpi.securedBarLabel")}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(securedPct)}
          className="mt-2 h-2 overflow-hidden rounded-full bg-canvas ring-1 ring-line ring-inset"
        >
          <div className="h-full bg-success" style={{ width: `${securedPct}%` }} />
        </div>
        <p className="mt-1 text-xs text-muted">{t("kpi.remaining", { amount: money(summary.remaining_amount) })}</p>
      </div>
    </section>
  );
}

function BlockCards({
  summary,
  blocks,
  canEdit,
}: {
  summary: BudgetPlanSummary;
  blocks: BudgetBlock[];
  canEdit: boolean;
}) {
  const blocksByCode = new Map(blocks.map((b) => [b.code, b]));
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {summary.blocks.map((blockSummary) => (
        <BlockCard
          key={blockSummary.code}
          blockSummary={blockSummary}
          blockModel={blocksByCode.get(blockSummary.code)}
          canEdit={canEdit}
        />
      ))}
    </div>
  );
}

function BlockCard({
  blockSummary,
  blockModel,
  canEdit,
}: {
  blockSummary: BudgetBlockSummary;
  blockModel?: BudgetBlock;
  canEdit: boolean;
}) {
  const t = useTranslations("FinancePlan");
  const tErrors = useTranslations("Errors");
  const money = useMoney();
  const queryClient = useQueryClient();
  const [configuring, setConfiguring] = useState(false);
  const [ratePercent, setRatePercent] = useState(() =>
    String(Math.round((Number(blockSummary.contingency_rate) || 0) * 10000) / 100),
  );
  const [contingencyStatus, setContingencyStatus] = useState<BudgetSponsorshipStatus>(
    blockModel?.contingency_status ?? "unsecured",
  );

  const saveBlock = useMutation({
    mutationFn: () => {
      const rateDecimal = (Number(ratePercent) / 100).toFixed(4);
      return updatePlanBlock(blockSummary.code, {
        contingency_rate: rateDecimal,
        contingency_status: contingencyStatus,
      });
    },
    onSuccess: async () => {
      setConfiguring(false);
      await refreshPlan(queryClient);
    },
  });

  const hasContingency = Number(blockSummary.contingency_rate) > 0 || blockSummary.code === "mate_rov";

  return (
    <article className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-5 shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold text-ink">{blockSummary.name}</h2>
            {blockSummary.project_code ? (
              <Badge tone="info">
                <bdi dir="ltr">{blockSummary.project_code}</bdi>
              </Badge>
            ) : null}
          </div>
          {blockSummary.subtitle ? <p className="text-xs text-muted">{blockSummary.subtitle}</p> : null}
        </div>
        <div className="text-end">
          <p className="text-lg font-semibold text-ink tabular-nums" dir="ltr">
            {money(blockSummary.total)}
          </p>
          <p className="text-xs text-muted">
            {t("blocks.securedSummary", {
              secured: money(blockSummary.secured_amount),
              percent: blockSummary.secured_percentage,
            })}
          </p>
        </div>
      </div>

      {blockSummary.sub_blocks.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {blockSummary.sub_blocks.map((sb) => (
            <span
              key={sb.code}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas px-2.5 py-1 text-xs"
            >
              <Layers className="size-3.5 text-muted" aria-hidden="true" />
              <span className="font-medium text-ink">{t(`subBlock.${sb.code as BudgetSubBlock}`)}</span>
              <span className="text-muted tabular-nums" dir="ltr">
                {money(sb.total)}
              </span>
            </span>
          ))}
        </div>
      ) : null}

      {hasContingency ? (
        <div className="mt-auto space-y-3 border-t border-line pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="inline-flex items-center gap-1.5 text-muted">
              <Percent className="size-3.5" aria-hidden="true" />
              {t("blocks.contingencyLine", {
                rate: String(Math.round((Number(blockSummary.contingency_rate) || 0) * 100)),
                amount: money(blockSummary.contingency_amount),
              })}
            </span>
            {canEdit && !configuring ? (
              <Button size="sm" variant="ghost" onClick={() => setConfiguring(true)}>
                <SlidersHorizontal className="size-3.5" aria-hidden="true" />
                {t("blocks.configureContingency")}
              </Button>
            ) : null}
          </div>

          {configuring ? (
            <form
              className="space-y-3 rounded-lg border border-line bg-canvas p-3"
              onSubmit={(event: FormEvent) => {
                event.preventDefault();
                saveBlock.mutate();
              }}
            >
              {saveBlock.isError ? <Alert tone="error">{errorText(saveBlock.error, tErrors)}</Alert> : null}
              <div className="grid gap-3 sm:grid-cols-2">
                <TextField
                  label={t("blocks.contingencyRateLabel")}
                  type="number"
                  min={0}
                  max={100}
                  step="0.5"
                  inputMode="decimal"
                  value={ratePercent}
                  onChange={(event) => setRatePercent(event.target.value)}
                />
                <SelectField
                  label={t("blocks.contingencyStatusLabel")}
                  value={contingencyStatus}
                  onChange={(event) => setContingencyStatus(event.target.value as BudgetSponsorshipStatus)}
                >
                  {BUDGET_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {t(`status.${st}`)}
                    </option>
                  ))}
                </SelectField>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" size="sm" loading={saveBlock.isPending}>
                  {t("form.save")}
                </Button>
                <Button type="button" size="sm" variant="ghost" onClick={() => setConfiguring(false)}>
                  {t("form.cancel")}
                </Button>
              </div>
            </form>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}

function BudgetItemRow({
  item,
  canEdit,
  confirmDelete,
  deleting,
  onEdit,
  onAskDelete,
  onCancelDelete,
  onConfirmDelete,
}: {
  item: BudgetItem;
  canEdit: boolean;
  confirmDelete: boolean;
  deleting: boolean;
  onEdit: () => void;
  onAskDelete: () => void;
  onCancelDelete: () => void;
  onConfirmDelete: () => void;
}) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  const photoSrc = resolvePlanPhotoSrc(item.photo);
  const statusKey = (item.status || "unsecured") as BudgetSponsorshipStatus;

  return (
    <tr className="align-top transition-colors hover:bg-canvas/60">
      <td className="px-4 py-3">
        <div className="flex items-start gap-3">
          {photoSrc ? (
            <img
              src={photoSrc}
              alt={item.name}
              className="size-10 shrink-0 rounded-lg border border-line object-cover"
            />
          ) : (
            <span className="grid size-10 shrink-0 place-items-center rounded-lg border border-dashed border-line bg-canvas text-muted">
              <ImageIcon className="size-4" aria-hidden="true" />
            </span>
          )}
          <div className="min-w-0 space-y-1">
            <p dir="auto" className="font-medium text-ink">
              {item.name}
            </p>
            <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted">
              <span>{item.category}</span>
              {item.sub_block ? <Badge tone="neutral">{t(`subBlock.${item.sub_block}`)}</Badge> : null}
              {item.project_code ? (
                <Badge tone="info">
                  <bdi dir="ltr">{item.project_code}</bdi>
                </Badge>
              ) : null}
            </div>
            {item.description ? (
              <p dir="auto" className="text-xs text-muted">
                {item.description}
              </p>
            ) : null}
            {item.notes ? (
              <p dir="auto" className="text-xs text-muted italic">
                {item.notes}
              </p>
            ) : null}
          </div>
        </div>
      </td>
      <td className="px-3 py-3 text-sm text-ink">
        <p dir="auto">{item.supplier_ref_name ?? (item.supplier || "—")}</p>
        {item.supplier_ref_name && item.supplier && item.supplier !== item.supplier_ref_name ? (
          <p className="text-xs text-muted">{item.supplier}</p>
        ) : null}
      </td>
      <td className="px-3 py-3 text-end text-xs text-muted tabular-nums" dir="ltr">
        <div>
          {item.quantity} × {money(item.unit_price ?? "0")}
        </div>
        {Number(item.delivery_fee) > 0 ? <div>+ {money(item.delivery_fee ?? "0")}</div> : null}
      </td>
      <td className="px-3 py-3 text-end font-semibold text-ink tabular-nums" dir="ltr">
        {money(item.total_cost)}
      </td>
      <td className="px-3 py-3">
        <Badge tone={item.priority === "P1" ? "danger" : "neutral"}>{item.priority ?? "P1"}</Badge>
      </td>
      <td className="px-3 py-3">
        <Badge tone={statusTone(statusKey)}>
          {BUDGET_STATUSES.includes(statusKey) ? t(`status.${statusKey}`) : item.status_label}
        </Badge>
      </td>
      {canEdit ? (
        <td className="px-4 py-3 text-end">
          {confirmDelete ? (
            <div className="flex justify-end gap-1.5">
              <Button
                size="sm"
                variant="primary"
                className="bg-racing hover:bg-racing-strong"
                loading={deleting}
                onClick={onConfirmDelete}
              >
                {t("actions.confirmDelete")}
              </Button>
              <Button size="sm" variant="ghost" onClick={onCancelDelete}>
                {t("form.cancel")}
              </Button>
            </div>
          ) : (
            <div className="flex justify-end gap-1">
              <Button
                size="sm"
                variant="ghost"
                aria-label={t("actions.editItem", { name: item.name })}
                onClick={onEdit}
              >
                <Pencil className="size-4" aria-hidden="true" />
              </Button>
              <Button
                size="sm"
                variant="ghost"
                aria-label={t("actions.deleteItem", { name: item.name })}
                onClick={onAskDelete}
              >
                <Trash2 className="size-4" aria-hidden="true" />
              </Button>
            </div>
          )}
        </td>
      ) : null}
    </tr>
  );
}

function ContingencyRow({
  line,
  colSpanActions,
}: {
  line: NonNullable<BudgetBlockSummary["contingency_line"]>;
  colSpanActions: boolean;
}) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  return (
    <tr className={cn("bg-canvas/80 align-top font-medium")}>
      <td className="px-4 py-3">
        <div className="flex items-start gap-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-lg border border-line bg-surface text-navy">
            <Percent className="size-4" aria-hidden="true" />
          </span>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-ink">{line.name}</span>
              <Badge tone="info">{t("table.computedBadge")}</Badge>
            </div>
            <p className="text-xs text-muted">{line.description || line.category}</p>
          </div>
        </div>
      </td>
      <td className="px-3 py-3 text-sm text-muted">{line.supplier || "—"}</td>
      <td className="px-3 py-3 text-end text-xs text-muted tabular-nums" dir="ltr">
        {line.rate_percentage}%
      </td>
      <td className="px-3 py-3 text-end font-semibold text-ink tabular-nums" dir="ltr">
        {money(line.total_cost)}
      </td>
      <td className="px-3 py-3">
        <Badge tone={line.priority === "P1" ? "danger" : "neutral"}>{line.priority}</Badge>
      </td>
      <td className="px-3 py-3">
        <Badge tone={statusTone(line.status)}>{t(`status.${line.status}`)}</Badge>
      </td>
      {colSpanActions ? <td className="px-4 py-3 text-end text-xs text-muted">—</td> : null}
    </tr>
  );
}
