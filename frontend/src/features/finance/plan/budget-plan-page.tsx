"use client";

/* eslint-disable @next/next/no-img-element -- Photos stream from the authenticated Django API endpoint or external spreadsheet URLs. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CalendarPlus,
  ClipboardList,
  Handshake,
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
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { BudgetBar, Figures, FinanceTabs, useMoney } from "@/features/finance/finance-parts";
import { useFinanceSummary } from "@/features/finance/queries";
import { useMe } from "@/features/auth/use-me";
import { useProjects } from "@/features/work/queries";
import { ApiError } from "@/lib/api/errors";
import { Link } from "@/i18n/navigation";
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
import { LinePurchases, PurchasesWithoutLineCard } from "./plan-purchases";
import { refreshPlan, usePlanBlocks, usePlanItems, usePlanSeasons, usePlanSummary } from "./queries";
import { SeasonBar } from "./season-bar";
import { StartPlanForm } from "./start-plan-form";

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
 * Procurement Budget Planner (Formula Student IC & EV + MATE ROV + contingency): one plan per season, opened on the
 * current one. The plans of the past seasons are read-only.
 * The admins edit it, Operations read it, a project manager edits the blocks of their team (backend: finance/permissions.py).
 */
export function BudgetPlanPage() {
  const t = useTranslations("FinancePlan");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();

  const me = useMe();
  const canAccessPlan = Boolean(me.data?.capabilities?.can_access_finance);
  const financeSummary = useFinanceSummary();
  /** The season chosen in the list; the current one until then. */
  const [season, setSeason] = useState<number | undefined>(undefined);
  const seasonsQuery = usePlanSeasons(canAccessPlan);
  const planSummaryQuery = usePlanSummary(season, canAccessPlan);
  const blocksQuery = usePlanBlocks(season, canAccessPlan);

  const [blockFilter, setBlockFilter] = useState("");
  const [subBlockFilter, setSubBlockFilter] = useState<BudgetSubBlock | "">("");
  const [priorityFilter, setPriorityFilter] = useState<BudgetPriority | "">("");
  const [statusFilter, setStatusFilter] = useState<BudgetSponsorshipStatus | "">("");
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search).trim();

  const [starting, setStarting] = useState(false);
  const [adding, setAdding] = useState(false);
  const [editingItem, setEditingItem] = useState<BudgetItem | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const filters: BudgetPlanItemFilters = {
    ...(season ? { season } : {}),
    ...(blockFilter ? { block: blockFilter } : {}),
    ...(subBlockFilter ? { sub_block: subBlockFilter } : {}),
    ...(priorityFilter ? { priority: priorityFilter } : {}),
    ...(statusFilter ? { status: statusFilter } : {}),
    ...(deferredSearch ? { search: deferredSearch } : {}),
  };
  const itemsQuery = usePlanItems(filters, canAccessPlan);

  const summary: BudgetPlanSummary | undefined = itemsQuery.data?.summary ?? planSummaryQuery.data;
  const canEdit = summary?.can_edit ?? false;
  const shownSeason = summary?.season;
  const seasons = seasonsQuery.data;
  const canStart = Boolean(seasons?.can_start && seasons.to_start.length > 0);
  /** The season has no plan yet, or none of its blocks is the viewer's. */
  const noPlan = summary?.blocks.length === 0;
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

  function showSeason(next: number | undefined) {
    setSeason(next);
    setBlockFilter("");
    setSubBlockFilter("");
    setPriorityFilter("");
    setStatusFilter("");
    setSearch("");
    setAdding(false);
    setEditingItem(null);
    setConfirmDeleteId(null);
  }

  const rovBlockSummary = summary?.blocks_by_code?.mate_rov;
  const showContingencyRow =
    rovBlockSummary?.contingency_line &&
    (!blockFilter || blockFilter === "mate_rov") &&
    !subBlockFilter &&
    !deferredSearch &&
    (!priorityFilter || rovBlockSummary.contingency_line.priority === priorityFilter) &&
    (!statusFilter || rovBlockSummary.contingency_line.status === statusFilter);

  return (
    <PageShell>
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

      {seasons && !isForbidden ? (
        <SeasonBar
          seasons={seasons.results}
          season={season ?? shownSeason?.id}
          onSeason={showSeason}
          action={
            canStart && !starting && !noPlan ? (
              <Button variant="secondary" onClick={() => setStarting(true)}>
                <CalendarPlus className="size-4" aria-hidden="true" />
                {t("season.prepare")}
              </Button>
            ) : null
          }
        />
      ) : null}

      {seasons && canStart && starting ? (
        <StartPlanForm
          seasons={seasons}
          initial={shownSeason?.id}
          onClose={() => setStarting(false)}
          onStarted={(started) => {
            setStarting(false);
            showSeason(started);
          }}
        />
      ) : null}

      {isForbidden ? (
        <Alert tone="info">{errorText(new ApiError(403, ""), tErrors)}</Alert>
      ) : planSummaryQuery.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(planSummaryQuery.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => planSummaryQuery.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : noPlan ? (
        starting ? null : (
          <EmptyState
            icon={<CalendarPlus />}
            title={t("season.noPlan", { season: shownSeason?.label ?? "" })}
            text={t(canStart ? "season.noPlanAdmin" : "season.noPlanOther")}
            action={canStart ? <Button onClick={() => setStarting(true)}>{t("season.start")}</Button> : undefined}
          />
        )
      ) : summary ? (
        <>
          <KpiStrip summary={summary} />
          <SpendingStrip summary={summary} />
          <BlockCards
            key={shownSeason?.id}
            summary={summary}
            blocks={blocks}
            canEdit={canEdit}
            canLink={canEdit && Boolean(seasons?.can_start)}
          />
        </>
      ) : (
        <div className="grid gap-4 sm:grid-cols-4" aria-hidden="true">
          {Array.from({ length: 4 }, (_, idx) => (
            <div key={idx} className="h-24 animate-pulse rounded-lg border border-line bg-surface" />
          ))}
        </div>
      )}

      {/* The purchases made before the plan followed them stay out of the plans of the past seasons. */}
      {shownSeason && !shownSeason.is_past && !noPlan && !isForbidden ? (
        <PurchasesWithoutLineCard season={shownSeason.id} />
      ) : null}

      {canEdit && shownSeason && (adding || editingItem) ? (
        <BudgetItemForm
          season={shownSeason.id}
          blocks={blocks}
          item={editingItem ?? undefined}
          defaultBlock={blockFilter || undefined}
          onClose={() => {
            setAdding(false);
            setEditingItem(null);
          }}
        />
      ) : null}

      <section className="space-y-4" hidden={noPlan || isForbidden}>
        <FilterBar
          label={t("filters.label")}
          active={[blockFilter, subBlockFilter, priorityFilter, statusFilter].filter(Boolean).length}
          search={
            <TextField
              label={t("filters.search")}
              type="search"
              icon={<Search />}
              placeholder={t("filters.searchPlaceholder")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          }
        >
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
        </FilterBar>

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
              <div key={idx} className="h-14 animate-pulse rounded-lg border border-line bg-surface" />
            ))}
          </div>
        ) : itemsQuery.data.results.length === 0 && !showContingencyRow ? (
          <EmptyState
            icon={<ClipboardList />}
            title={Object.keys(filters).some((key) => key !== "season") ? t("emptyFiltered") : t("empty")}
          />
        ) : (
          <div className="space-y-2">
            <p className="text-sm text-muted" aria-live="polite">
              {t("itemCount", {
                count: itemsQuery.data.results.length,
                shown: String(itemsQuery.data.results.length),
              })}
            </p>
            <PlanTable
              rows={[
                ...itemsQuery.data.results.map((item) => ({ item, line: null })),
                ...(showContingencyRow && rovBlockSummary?.contingency_line
                  ? [{ item: null, line: rovBlockSummary.contingency_line }]
                  : []),
              ]}
              canEdit={canEdit}
              deletion={{
                asked: confirmDeleteId,
                running: removeMutation.isPending ? removeMutation.variables : null,
                ask: setConfirmDeleteId,
                confirm: (id) => removeMutation.mutate(id),
              }}
              onEdit={(item) => {
                setAdding(false);
                setEditingItem(item);
              }}
            />
          </div>
        )}
      </section>
    </PageShell>
  );
}

function KpiStrip({ summary }: { summary: BudgetPlanSummary }) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  const securedPct = Math.min(100, Math.max(0, Number(summary.secured_percentage) || 0));
  const rovRatePct = Math.round((Number(summary.rov_contingency_rate) || 0) * 100);

  return (
    <Figures
      label={t("kpi.label")}
      figures={[
        {
          key: "all",
          label: t("kpi.grandTotal"),
          value: money(summary.grand_total),
          hint: t("itemCount", { count: summary.item_count, shown: String(summary.item_count) }),
        },
        { key: "fs", label: t("kpi.fsTotal"), value: money(summary.fs_total), hint: t("kpi.fsSubtitle") },
        {
          key: "rov",
          label: t("kpi.rovTotal"),
          value: money(summary.rov_total),
          hint: t("kpi.rovSubtitle", {
            base: money(summary.rov_items_total),
            rate: String(rovRatePct),
            contingency: money(summary.rov_contingency_amount),
          }),
        },
        {
          key: "secured",
          label: t("kpi.secured"),
          value: money(summary.secured_amount),
          hint: t("kpi.remaining", { amount: money(summary.remaining_amount) }),
        },
      ]}
    >
      <div className="flex items-center gap-4">
        <div
          role="meter"
          aria-label={t("kpi.securedBarLabel")}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(securedPct)}
          className="segments h-2.5 min-w-0 flex-1 overflow-hidden rounded-xs bg-line"
        >
          <div className="h-full bg-green" style={{ width: `${securedPct}%` }} />
        </div>
        <span className="flex shrink-0 items-baseline gap-2">
          <span className="text-xs text-muted">{t("kpi.secured")}</span>
          <span className="font-display text-xl leading-none font-bold text-navy tabular-nums" dir="ltr">
            {summary.secured_percentage}%
          </span>
        </span>
      </div>
    </Figures>
  );
}

/** What the purchases put on the lines take from the plan: ordered, then paid once delivered. */
function SpendingStrip({ summary }: { summary: BudgetPlanSummary }) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  const planned = Number(summary.grand_total);
  const taken = Number(summary.ordered_amount) + Number(summary.paid_amount);
  const left = Number(summary.left_amount);
  return (
    <Figures
      label={t("spending.label")}
      figures={[
        {
          key: "ordered",
          label: t("table.ordered"),
          value: money(summary.ordered_amount),
          hint: t("spending.orderedHint"),
        },
        { key: "paid", label: t("table.paid"), value: money(summary.paid_amount), hint: t("spending.paidHint") },
        {
          key: "left",
          label: t("table.left"),
          value: money(left),
          hint: t("spending.leftHint"),
          danger: left < 0,
        },
        {
          key: "over",
          label: t("spending.over"),
          value: String(summary.over_count),
          hint: t("spending.overHint"),
          danger: summary.over_count > 0,
        },
      ]}
    >
      <BudgetBar
        budget={{
          allocated_amount: summary.grand_total,
          spent: summary.paid_amount,
          committed: summary.ordered_amount,
          is_over: Number(summary.paid_amount) > planned,
          will_exceed: taken > planned,
        }}
        withLegend
      />
    </Figures>
  );
}

function BlockCards({
  summary,
  blocks,
  canEdit,
  canLink,
}: {
  summary: BudgetPlanSummary;
  blocks: BudgetBlock[];
  canEdit: boolean;
  /** Chooses the project of a block, whose manager then fills it (club admins). */
  canLink: boolean;
}) {
  const blocksByCode = new Map(blocks.map((b) => [b.code, b]));
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      {summary.blocks.map((blockSummary) => (
        <BlockCard
          key={blockSummary.code}
          blockSummary={blockSummary}
          blockModel={blocksByCode.get(blockSummary.code)}
          season={summary.season?.id ?? 0}
          canEdit={canEdit}
          canLink={canLink}
        />
      ))}
    </div>
  );
}

function BlockCard({
  blockSummary,
  blockModel,
  season,
  canEdit,
  canLink,
}: {
  blockSummary: BudgetBlockSummary;
  blockModel?: BudgetBlock;
  season: number;
  canEdit: boolean;
  canLink: boolean;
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
      return updatePlanBlock(
        blockSummary.code,
        { contingency_rate: rateDecimal, contingency_status: contingencyStatus },
        season,
      );
    },
    onSuccess: async () => {
      setConfiguring(false);
      await refreshPlan(queryClient);
    },
  });

  const hasContingency = Number(blockSummary.contingency_rate) > 0 || blockSummary.code === "mate_rov";

  return (
    <article className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5">
      <div className="space-y-2.5">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
              <span className="heading-mark" aria-hidden="true" />
              {blockSummary.name}
            </h2>
            {blockSummary.project_code ? (
              <Badge tone="info">
                <bdi dir="ltr">{blockSummary.project_code}</bdi>
              </Badge>
            ) : null}
          </div>
          {blockSummary.subtitle ? <p className="text-xs text-muted">{blockSummary.subtitle}</p> : null}
          {canLink ? <BlockProject block={blockSummary} season={season} /> : null}
        </div>
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <p className="font-display text-2xl leading-none font-bold whitespace-nowrap text-navy tabular-nums">
            {money(blockSummary.total)}
          </p>
          <p className="text-xs text-muted">
            {t("blocks.securedSummary", {
              secured: money(blockSummary.secured_amount),
              percent: blockSummary.secured_percentage,
            })}
          </p>
          <p className={cn("text-xs", Number(blockSummary.left_amount) < 0 ? "text-racing-strong" : "text-muted")}>
            {t("blocks.spending", {
              ordered: money(blockSummary.ordered_amount),
              paid: money(blockSummary.paid_amount),
              left: money(blockSummary.left_amount),
            })}
          </p>
        </div>
      </div>

      {blockSummary.sub_blocks.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {blockSummary.sub_blocks.map((sb) => (
            <span
              key={sb.code}
              className="inline-flex max-w-full flex-wrap items-center gap-1.5 rounded border border-line bg-canvas px-2.5 py-1 text-xs"
            >
              <Layers className="size-3.5 text-muted" aria-hidden="true" />
              <span className="font-medium text-ink">{t(`subBlock.${sb.code as BudgetSubBlock}`)}</span>
              <span className="whitespace-nowrap text-muted tabular-nums">{money(sb.total)}</span>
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
              className="space-y-3 rounded-md border border-line bg-canvas p-3"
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

/** Links the block to a project: its manager then sees the block and fills it. */
function BlockProject({ block, season }: { block: BudgetBlockSummary; season: number }) {
  const t = useTranslations("FinancePlan");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const projects = useProjects();
  const link = useMutation({
    mutationFn: (project: number | null) => updatePlanBlock(block.code, { project }, season),
    onSuccess: async () => {
      setOpen(false);
      await refreshPlan(queryClient);
    },
  });
  if (!open) {
    return (
      <Button size="sm" variant="ghost" className="-ms-3" onClick={() => setOpen(true)}>
        {block.project_id ? t("blocks.changeProject") : t("blocks.linkProject")}
      </Button>
    );
  }
  return (
    <div className="space-y-2 pt-1">
      {link.isError ? <Alert tone="error">{errorText(link.error, tErrors)}</Alert> : null}
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-0 flex-1 basis-56">
          <SelectField
            label={t("blocks.projectOf", { block: block.name })}
            value={block.project_id ?? ""}
            disabled={link.isPending || !projects.data}
            onChange={(event) => link.mutate(event.target.value ? Number(event.target.value) : null)}
          >
            <option value="">{t("form.noProject")}</option>
            {(projects.data ?? []).map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </SelectField>
        </div>
        <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
          {t("form.cancel")}
        </Button>
      </div>
      <p className="text-xs text-muted">{t("season.projectHint")}</p>
    </div>
  );
}

type PlanRow =
  { item: BudgetItem; line: null } | { item: null; line: NonNullable<BudgetBlockSummary["contingency_line"]> };

/** The lines of the plan, and the contingency the server computes from them. */
function PlanTable({
  rows,
  canEdit,
  deletion,
  onEdit,
}: {
  rows: PlanRow[];
  canEdit: boolean;
  deletion: {
    /** The line whose removal awaits a confirmation. */
    asked: number | null;
    running: number | null;
    ask: (id: number | null) => void;
    confirm: (id: number) => void;
  };
  onEdit: (item: BudgetItem) => void;
}) {
  const t = useTranslations("FinancePlan");
  const money = useMoney();
  const columns: Column<PlanRow>[] = [
    {
      key: "item",
      header: t("table.item"),
      cell: ({ item, line }) => (item ? <ItemCell item={item} /> : <ContingencyCell line={line} />),
    },
    {
      key: "planned",
      header: t("table.planned"),
      numeric: true,
      className: "whitespace-nowrap text-navy",
      cell: ({ item, line }) => (
        <div className="text-end">
          {money((item ?? line).total_cost)}
          {/* How it is made up: the quantity, the price, the delivery. */}
          <div className="font-sans text-xs font-normal text-muted">
            {item ? (
              <>
                <bdi dir="ltr">
                  {Number(item.quantity)} × {money(item.unit_price ?? "0")}
                </bdi>
                {Number(item.delivery_fee) > 0 ? (
                  <div>
                    <bdi dir="ltr">+ {money(item.delivery_fee ?? "0")}</bdi>
                  </div>
                ) : null}
              </>
            ) : (
              <bdi dir="ltr">{line.rate_percentage}%</bdi>
            )}
          </div>
        </div>
      ),
    },
    {
      key: "ordered",
      header: t("table.ordered"),
      numeric: true,
      className: "whitespace-nowrap text-ink",
      cell: ({ item }) => (item ? <Spent amount={item.ordered} /> : <Spent amount="0" />),
    },
    {
      key: "paid",
      header: t("table.paid"),
      numeric: true,
      className: "whitespace-nowrap text-ink",
      cell: ({ item }) => (item ? <Spent amount={item.paid} /> : <Spent amount="0" />),
    },
    {
      key: "left",
      header: t("table.left"),
      numeric: true,
      className: "whitespace-nowrap text-navy",
      cell: ({ item, line }) => {
        const left = Number(item ? item.left : line.total_cost);
        return (
          <div className={cn("text-end", left < 0 && "text-racing-strong")}>
            {money(left)}
            {left < 0 ? <div className="font-sans text-xs font-semibold">{t("table.over")}</div> : null}
          </div>
        );
      },
    },
    {
      key: "priority",
      header: t("table.priority"),
      cell: ({ item, line }) => {
        const priority = (item ?? line).priority ?? "P1";
        // P1 comes first: strong, not red, which means late or blocked.
        return <Badge tone={priority === "P1" ? "strong" : "neutral"}>{priority}</Badge>;
      },
    },
    {
      key: "status",
      header: t("table.status"),
      cell: ({ item, line }) => {
        const status = ((item ?? line).status || "unsecured") as BudgetSponsorshipStatus;
        return (
          <Badge tone={statusTone(status)}>
            {BUDGET_STATUSES.includes(status) ? t(`status.${status}`) : (item ?? line).status_label}
          </Badge>
        );
      },
    },
  ];
  if (canEdit) {
    columns.push({
      key: "actions",
      header: t("table.actions"),
      hiddenHeader: true,
      className: "@max-3xl:justify-end! text-end @max-3xl:empty:hidden",
      cell: ({ item }) =>
        !item ? null : deletion.asked === item.id ? (
          <div className="flex justify-end gap-1.5">
            <Button size="sm" loading={deletion.running === item.id} onClick={() => deletion.confirm(item.id)}>
              {t("actions.confirmDelete")}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => deletion.ask(null)}>
              {t("form.cancel")}
            </Button>
          </div>
        ) : (
          <div className="flex justify-end">
            <Button
              size="sm"
              variant="ghost"
              aria-label={t("actions.editItem", { name: item.name })}
              onClick={() => onEdit(item)}
            >
              <Pencil className="size-4" aria-hidden="true" />
            </Button>
            <Button
              size="sm"
              variant="ghost"
              aria-label={t("actions.deleteItem", { name: item.name })}
              onClick={() => deletion.ask(item.id)}
            >
              <Trash2 className="size-4" aria-hidden="true" />
            </Button>
          </div>
        ),
    });
  }
  return (
    <DataTable
      label={t("title")}
      columns={columns}
      rows={rows}
      rowKey={({ item }) => item?.id ?? "contingency"}
      rowProps={({ item }) => (item ? {} : { className: "bg-canvas" })}
    />
  );
}

/** An amount, or a dash when nothing was spent: the lines in progress stand out. */
function Spent({ amount }: { amount: string }) {
  const money = useMoney();
  return Number(amount) > 0 ? money(amount) : <span className="font-sans font-normal text-subtle">—</span>;
}

function ItemCell({ item }: { item: BudgetItem }) {
  const t = useTranslations("FinancePlan");
  const supplier = item.supplier_ref_name || item.supplier;
  const photoSrc = resolvePlanPhotoSrc(item.photo);
  return (
    <div className="flex min-w-0 items-start gap-3">
      {photoSrc ? (
        <img src={photoSrc} alt={item.name} className="size-10 shrink-0 rounded-md border border-line object-cover" />
      ) : (
        <span className="grid size-10 shrink-0 place-items-center rounded-md border border-dashed border-line bg-canvas text-subtle">
          <ImageIcon className="size-4" aria-hidden="true" />
        </span>
      )}
      <div className="min-w-0 space-y-1">
        <p dir="auto" className="font-semibold break-words text-ink rtl:text-right">
          {item.name}
        </p>
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted">
          <span>{item.category}</span>
          {item.sub_block ? (
            <Badge tone="neutral" className="shrink whitespace-normal">
              {t(`subBlock.${item.sub_block}`)}
            </Badge>
          ) : null}
          {item.project_code ? (
            <Badge tone="info">
              <bdi dir="ltr">{item.project_code}</bdi>
            </Badge>
          ) : null}
          {item.sponsor ? (
            <Link href={`/finance/sponsors/${item.sponsor.id}`} className="hover:opacity-80">
              <Badge tone="success">
                <Handshake className="size-3.5" aria-hidden="true" />
                <bdi>{item.sponsor.name}</bdi>
              </Badge>
            </Link>
          ) : null}
        </div>
        {supplier ? (
          <p className="text-xs break-words text-muted">
            {t.rich("table.supplierIs", { supplier, name: (chunks) => <bdi>{chunks}</bdi> })}
          </p>
        ) : null}
        {item.description ? (
          <p dir="auto" className="text-xs break-words text-muted rtl:text-right">
            {item.description}
          </p>
        ) : null}
        {item.notes ? (
          <p dir="auto" className="text-xs break-words text-muted italic rtl:text-right">
            {item.notes}
          </p>
        ) : null}
        <LinePurchases item={item} />
      </div>
    </div>
  );
}

function ContingencyCell({ line }: { line: NonNullable<BudgetBlockSummary["contingency_line"]> }) {
  const t = useTranslations("FinancePlan");
  return (
    <div className="flex min-w-0 items-start gap-3">
      <span className="grid size-10 shrink-0 place-items-center rounded-md border border-line bg-surface text-navy">
        <Percent className="size-4" aria-hidden="true" />
      </span>
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-ink">{line.name}</span>
          <Badge tone="info">{t("table.computedBadge")}</Badge>
        </div>
        <p className="text-xs text-muted">{line.description || line.category}</p>
      </div>
    </div>
  );
}
