"use client";

import { ClipboardList, Plus, Search, Zap } from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useState } from "react";
import { buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { LoadError } from "@/components/ui/load-error";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import { WORK_ORDER_STATUSES, type WorkOrder, type WorkOrderStatus } from "../api";
import { ProgressMeter, ProposalBadge, WorkOrderStatusBadge } from "../badges";
import { isoDay } from "../hub/parts";
import { useSeasons, useWorkMe, useWorkOrders } from "../queries";
import { DepartmentName } from "../rows";
import { WorkflowHeader } from "../workflow-header";
import { isProposal, proposalOutline, useDay } from "./shared";

/** "all" seasons, or a season id; null until chosen: the current season. */
type SeasonChoice = "all" | number | null;

/** The Work Orders, filtered by status, season and words; the proposals the viewer may see on request. */
export function WorkOrdersList() {
  const t = useTranslations("WorkOrders");
  const tFlow = useTranslations("Workflow");
  const me = useWorkMe();
  const seasons = useSeasons();
  const [status, setStatus] = useState<WorkOrderStatus | "">("");
  const [seasonChoice, setSeasonChoice] = useState<SeasonChoice>(null);
  const [search, setSearch] = useState("");
  const [withProposals, setWithProposals] = useState(false);
  const words = useDeferredValue(search.trim());

  const season =
    seasonChoice === null ? (me.data?.current_season?.id ?? null) : seasonChoice === "all" ? null : seasonChoice;
  // The filters the API reads (season, status, search, proposals=include): typed loosely by the API schema.
  const filters = {
    ...(season ? { season } : {}),
    ...(status ? { status } : {}),
    ...(words ? { search: words } : {}),
    ...(withProposals ? { proposals: "include" } : {}),
  };
  // Waits for the viewer's current season before the first read (or reads everything if that failed).
  const orders = useWorkOrders(filters, seasonChoice !== null || !!me.data || me.isError);

  return (
    <PageShell>
      <WorkflowHeader current="workOrders" description={t("listIntro")}>
        <div className="flex flex-wrap gap-2.5 max-sm:w-full max-sm:*:flex-1">
          <Link href="/work/orders/small-job" className={buttonClassName("secondary")}>
            <Zap className="size-4" aria-hidden="true" />
            {t("smallJob")}
          </Link>
          <Link href="/work/orders/new" className={buttonClassName()}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newWorkOrder")}
          </Link>
        </div>
      </WorkflowHeader>

      <FilterBar
        label={tFlow("filters")}
        active={Number(!!status) + Number(withProposals)}
        search={
          <TextField
            label={t("search")}
            type="search"
            icon={<Search />}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        }
      >
        <SelectField
          label={t("status")}
          value={status}
          onChange={(event) => setStatus(event.target.value as WorkOrderStatus | "")}
        >
          <option value="">{t("allStatuses")}</option>
          {WORK_ORDER_STATUSES.map((value) => (
            <option key={value} value={value}>
              {tFlow(`workOrderStatus.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("season")}
          value={season ? String(season) : "all"}
          onChange={(event) => setSeasonChoice(event.target.value === "all" ? "all" : Number(event.target.value))}
        >
          <option value="all">{t("allSeasons")}</option>
          {(seasons.data ?? []).map((item) => (
            <option key={item.id} value={item.id}>
              {item.label}
            </option>
          ))}
        </SelectField>
        <label className="flex h-11 items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            className="size-4 accent-navy"
            checked={withProposals}
            onChange={(event) => setWithProposals(event.target.checked)}
          />
          {t("includeProposals")}
        </label>
      </FilterBar>

      {orders.error ? (
        <LoadError error={orders.error} />
      ) : !orders.data ? (
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      ) : orders.data.length === 0 ? (
        <EmptyState
          icon={<ClipboardList />}
          title={t("emptyList")}
          action={
            <Link href="/work/orders/new" className={buttonClassName("secondary", "sm")}>
              {t("newWorkOrder")}
            </Link>
          }
        />
      ) : (
        <WorkOrdersTable orders={orders.data} />
      )}
    </PageShell>
  );
}

/** `withBudget`: false on the pages outside the work module, where no budget is ever shown. */
export function WorkOrdersTable({ orders, withBudget = true }: { orders: WorkOrder[]; withBudget?: boolean }) {
  const t = useTranslations("WorkOrders");
  const tFlow = useTranslations("Workflow");
  const tHub = useTranslations("WorkHub");
  const day = useDay();
  const today = isoDay();
  // The budget is absent for whoever may not see it (guide §2.1): no column at all then, never an empty one.
  const showBudget = withBudget && orders.some((order) => "budget_tier" in order);
  const columns: Column<WorkOrder>[] = [
    {
      key: "title",
      header: t("detailTitle"),
      className: "@3xl:w-[30%]",
      cell: (order) => (
        <div className="min-w-0 space-y-0.5">
          <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
            <Link href={`/work/orders/${order.id}`} className="font-semibold break-words text-navy hover:text-racing">
              <bdi>{order.title}</bdi>
            </Link>
            <ProposalBadge status={order.proposal_status || null} />
          </span>
          <span className="block text-xs text-muted">
            {order.code ? (
              <span className="font-mono tabular-nums" dir="ltr">
                {order.code}
              </span>
            ) : null}
            {order.code && order.project ? " · " : null}
            {order.project ? <bdi>{order.project.name}</bdi> : null}
          </span>
        </div>
      ),
    },
    {
      key: "department",
      header: t("department"),
      className: "@3xl:min-w-40",
      cell: (order) =>
        order.department ? <DepartmentName id={order.department.id} name={order.department.name} /> : "—",
    },
    {
      key: "status",
      header: t("status"),
      cell: (order) => (order.status ? <WorkOrderStatusBadge status={order.status} /> : null),
    },
    {
      key: "progress",
      header: tFlow("progress"),
      cell: (order) => (
        <ProgressMeter value={order.progress} label={t("progressOf", { title: order.title })} className="w-36" />
      ),
    },
    { key: "active", header: t("activeDeliverables"), numeric: true, cell: (order) => order.deliverable_count },
    {
      key: "deadline",
      header: t("nextDeadline"),
      className: "whitespace-nowrap",
      cell: (order) => {
        if (!order.next_deadline) {
          return <span className="text-muted">—</span>;
        }
        const late = order.next_deadline < today && order.status !== "completed" && order.status !== "cancelled";
        return (
          <span className={cn("tabular-nums @max-3xl:text-end", late && "font-semibold text-racing-strong")}>
            {day(order.next_deadline)}
            {late ? <span className="block text-xs">{tHub("dashboard.cards.overdue")}</span> : null}
          </span>
        );
      },
    },
  ];
  if (showBudget) {
    columns.push({
      key: "budget",
      header: t("budget"),
      numeric: true,
      cell: (order) =>
        "budget_tier" in order
          ? (order.budget_tier ?? <span className="font-sans text-xs font-normal text-muted">{t("budgetUnset")}</span>)
          : null,
    });
  }
  return (
    <DataTable
      label={tFlow("tabs.workOrders")}
      columns={columns}
      rows={orders}
      rowKey={(order) => order.id}
      rowProps={(order) =>
        isProposal(order.proposal_status) ? { className: proposalOutline, "data-proposal": true } : {}
      }
    />
  );
}
