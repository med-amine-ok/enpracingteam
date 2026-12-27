"use client";

import { ListChecks, Play } from "lucide-react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { LoadError } from "@/components/ui/load-error";
import { MoreLink } from "@/components/ui/more-link";
import { PageShell } from "@/components/ui/page-shell";
import { DELIVERABLE_STATUSES, deliverableAction, type Deliverable } from "../api";
import { useDeliverables } from "../queries";
import { DeliverableRow } from "../rows";
import { WorkflowHeader } from "../workflow-header";
import { MutationError, useWorkMutation } from "./shared";

/** Work Orders in which a Deliverable may be started (spec §3.3: active or in progress). */
const RUNNING = new Set(["active", "in_progress"]);

/** What an assigned member does next with a Deliverable, by its workflow status. */
export type NextAction = "waitReady" | "start" | "resume" | "work" | "awaitReview" | "done" | "none";

export function nextAction(item: Deliverable): NextAction {
  switch (item.status ?? "draft") {
    case "draft":
      return "waitReady";
    case "ready":
      return RUNNING.has(item.work_order.status ?? "") ? "start" : "waitReady";
    case "revision_requested":
      return RUNNING.has(item.work_order.status ?? "") ? "resume" : "work";
    case "in_progress":
      return "work";
    case "submitted":
      return "awaitReview";
    case "validated":
      return "done";
    default:
      return "none";
  }
}

const MY_FILTERS = { assignee: "me" } as Parameters<typeof useDeliverables>[0];

/** /work/my: the viewer's Deliverables, grouped by workflow status, each with its next step. */
export function MyWork() {
  const t = useTranslations("Deliverables");
  const tWorkflow = useTranslations("Workflow");
  const deliverables = useDeliverables(MY_FILTERS);
  const groups = DELIVERABLE_STATUSES.map((status) => ({
    status,
    items: (deliverables.data ?? []).filter((item) => (item.status ?? "draft") === status),
  })).filter((group) => group.items.length > 0);
  return (
    <PageShell>
      <WorkflowHeader current="myWork" description={t("myWorkIntro")} />
      {deliverables.isPending ? (
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      ) : deliverables.isError ? (
        <LoadError error={deliverables.error} />
      ) : groups.length === 0 ? (
        <EmptyState icon={<ListChecks />} title={t("myWorkEmpty")} />
      ) : (
        groups.map((group) => (
          <Card
            key={group.status}
            flush
            title={tWorkflow(`deliverableStatus.${group.status}`)}
            action={
              <span className="font-display text-lg leading-none font-bold text-muted tabular-nums">
                {group.items.length}
              </span>
            }
          >
            <ul className="divide-y divide-line">
              {group.items.map((item) => (
                <MyItem key={item.id} item={item} />
              ))}
            </ul>
          </Card>
        ))
      )}
    </PageShell>
  );
}

function MyItem({ item }: { item: Deliverable }) {
  const t = useTranslations("Deliverables");
  const next = nextAction(item);
  const start = useWorkMutation(() => deliverableAction(item.id, "start"));
  return (
    <DeliverableRow
      item={item}
      actions={
        next === "start" || next === "resume" ? (
          <Button size="sm" loading={start.isPending} onClick={() => start.mutate()}>
            <Play className="size-4" aria-hidden="true" />
            {t(next)}
          </Button>
        ) : null
      }
    >
      {next === "start" || next === "resume" || next === "none" ? null : (
        <p className="relative text-sm">
          <MoreLink href={`/work/deliverables/${item.id}`}>{t(`next.${next}`)}</MoreLink>
        </p>
      )}
      <MutationError error={start.error} />
    </DeliverableRow>
  );
}
