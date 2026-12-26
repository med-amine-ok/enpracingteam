"use client";

import { useTranslations } from "next-intl";
import { Fragment, type ReactNode } from "react";
import { DateTile } from "@/components/ui/date-tile";
import { UnitMark } from "@/components/ui/unit-mark";
import { useOrgUnits, useUnitLivery } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import type { Deliverable, WorkOrderStatus } from "./api";
import { DeliverableStates, ProgressMeter, ProposalBadge, WorkOrderStatusBadge } from "./badges";
import { deadlineOf, isoDay, useDates } from "./hub/parts";

/** Statuses in which a deadline still runs: a submitted Deliverable waits for its reviewer, not for its member. */
const RUNNING = new Set(["ready", "in_progress", "revision_requested"]);

/** Its deadline has passed and the work is still to be done (the same rule as the "Late" figure's list). */
export function isLate(item: Deliverable) {
  const deadline = deadlineOf(item);
  return deadline !== null && deadline < isoDay() && RUNNING.has(item.status ?? "draft");
}

/** "D-1 · Model the battery box", or the title alone. */
export function codeAndTitle(item: { code?: string | null; title: string }) {
  return [item.code, item.title].filter(Boolean).join(" · ");
}

/** The name of a department after the mark of its colour. Without its `id`, it is found by its name. */
export function DepartmentName({ id, name, className }: { id?: number; name: string; className?: string }) {
  const units = useOrgUnits();
  const liveryOf = useUnitLivery();
  const unit = units.data?.find((item) => (id === undefined ? item.name === name : item.id === id));
  return (
    <UnitMark color={liveryOf(unit?.code, unit?.type).color} className={className}>
      {name}
    </UnitMark>
  );
}

/** A proposal is never shown like official work (guide §11.2). */
export function isProposal(status: string | null | undefined) {
  return !!status && status !== "approved";
}

export const proposalOutline = "outline-2 -outline-offset-2 outline-dashed outline-warning/60";

/**
 * A Deliverable in a list: the day it is due, its name, its Work Order and project, its progress and its three
 * states (front guide §1.3). The whole line opens it; `actions` stay on top of that link.
 */
export function DeliverableRow({
  item,
  withOrder = true,
  note,
  actions,
  children,
}: {
  item: Deliverable;
  /** false on the page of its Work Order. */
  withOrder?: boolean;
  /** Said after its deadline (its weight, for a Head). */
  note?: string;
  actions?: ReactNode;
  /** Under the line: why its action failed. */
  children?: ReactNode;
}) {
  const t = useTranslations("WorkHub");
  const tWorkflow = useTranslations("Workflow");
  const { day } = useDates();
  const late = isLate(item);
  const proposal = isProposal(item.proposal_status);
  const moved = item.effective_deadline && item.original_deadline && item.effective_deadline !== item.original_deadline;
  const facts: ReactNode[] = [
    withOrder ? <bdi key="order">{codeAndTitle(item.work_order)}</bdi> : null,
    withOrder && item.work_order.project ? <bdi key="project">{item.work_order.project.name}</bdi> : null,
    late ? (
      <span key="late" className="font-semibold text-racing-strong">
        {t("dashboard.cards.overdue")}
      </span>
    ) : null,
    moved ? (
      <span key="moved">
        {tWorkflow("originalDeadline")} : {day(item.original_deadline)}
      </span>
    ) : null,
    note ? <span key="note">{note}</span> : null,
  ].filter(Boolean);
  return (
    <li
      className={cn(
        "relative flex items-center gap-4 px-4 py-3 transition-colors hover:bg-canvas sm:px-5",
        proposal && proposalOutline,
      )}
    >
      <DateTile date={deadlineOf(item)} tone={late ? "late" : "plain"} />
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <div className="min-w-0 flex-1 basis-56 text-sm leading-snug">
            <Link
              href={`/work/deliverables/${item.id}`}
              className="font-semibold break-words text-navy after:absolute after:inset-0 hover:text-racing"
            >
              <bdi>{codeAndTitle(item)}</bdi>
            </Link>
            {facts.length > 0 ? (
              <p className="mt-0.5 text-xs text-muted">
                {facts.map((fact, index) => (
                  <Fragment key={index}>
                    {index > 0 ? " · " : null}
                    {fact}
                  </Fragment>
                ))}
              </p>
            ) : null}
          </div>
          <ProgressMeter
            value={proposal ? null : (item.progress ?? 0)}
            label={`${tWorkflow("progress")} · ${item.title}`}
            className="w-32"
          />
          {proposal ? (
            <ProposalBadge status={item.proposal_status || null} />
          ) : (
            <DeliverableStates
              status={item.status ?? "draft"}
              depState={item.dep_state ?? "no_blocking_dependencies"}
              executionState={item.execution_state ?? "normal"}
              className="sm:min-w-32 sm:justify-end"
            />
          )}
          {actions ? <div className="relative flex shrink-0 items-center gap-2">{actions}</div> : null}
        </div>
        {children}
      </div>
    </li>
  );
}

/** A Work Order in a list of progress: its name, its department, its status and how far it is. */
export function WorkOrderRow({
  order,
  department,
  children,
}: {
  order: { id: number; code?: string | null; title: string; status?: WorkOrderStatus; progress?: number | null };
  department: { id?: number; name: string };
  /** Beside its status. */
  children?: ReactNode;
}) {
  const tWorkflow = useTranslations("Workflow");
  return (
    <li className="relative flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 transition-colors hover:bg-canvas sm:px-5">
      <div className="min-w-0 flex-1 basis-56 text-sm leading-snug">
        <Link
          href={`/work/orders/${order.id}`}
          className="font-semibold break-words text-navy after:absolute after:inset-0 hover:text-racing"
        >
          <bdi>{codeAndTitle(order)}</bdi>
        </Link>
        <p className="mt-0.5 text-xs text-muted">
          <DepartmentName {...department} />
        </p>
      </div>
      <span className="flex flex-wrap items-center gap-1.5 sm:justify-end">
        {children}
        {order.status ? <WorkOrderStatusBadge status={order.status} /> : null}
      </span>
      <ProgressMeter value={order.progress} label={tWorkflow("progress")} className="w-40" />
    </li>
  );
}
