"use client";

import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { BackLink } from "@/components/ui/back-link";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { PageShell } from "@/components/ui/page-shell";
import { DeliverableStock } from "@/features/stock/journal-page";
import { subsystemLabel } from "@/features/subsystems/subsystem-label";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import { DependencyStateBadge, DeliverableStatusBadge, ExecutionStateBadge } from "../badges";
import type { DeliverableDetail } from "../api";
import { useDeliverable } from "../queries";
import { isProposal, proposalOutline } from "../rows";
import { SummaryCard } from "../summary-card";
import { WorkflowHeader } from "../workflow-header";
import { DeliverableActions, EditDetails, ProposalBanner } from "./actions";
import { ActivityTimeline } from "./activity";
import { Assignments } from "./assignments";
import { Blockers } from "./blockers";
import { Comments } from "./comments";
import { Dependencies, endName } from "./dependencies";
import { Milestones } from "./milestones";
import { ProgressSlider } from "./progress-slider";
import { Relief } from "./relief";
import { ReviewPanel, SubmitForm, Submissions } from "./submissions";
import { Detail, decimal, memberName, useDates } from "./shared";

/** /work/deliverables/[id]: the principal execution page (guide §6.2). */
export function DeliverableView() {
  const t = useTranslations("Deliverables");
  const params = useParams<{ id: string }>();
  const id = Number(params.id) || 0;
  const deliverable = useDeliverable(id);
  return (
    <PageShell>
      <BackLink href="/work/deliverables">{t("backToList")}</BackLink>
      {deliverable.isPending ? (
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      ) : deliverable.isError ? (
        <LoadError error={deliverable.error} />
      ) : (
        <DeliverablePage deliverable={deliverable.data} />
      )}
    </PageShell>
  );
}

export function DeliverablePage({ deliverable }: { deliverable: DeliverableDetail }) {
  const t = useTranslations("Deliverables");
  const [editing, setEditing] = useState(false);
  const { rights } = deliverable;
  return (
    <div className="space-y-5">
      <WorkflowHeader current="deliverables" code={deliverable.code} title={<bdi>{deliverable.title}</bdi>}>
        <DeliverableActions deliverable={deliverable} onEdit={() => setEditing(true)} />
      </WorkflowHeader>
      <Summary deliverable={deliverable} />
      <ProposalBanner deliverable={deliverable} />
      {editing && rights.edit ? <EditDetails deliverable={deliverable} onClose={() => setEditing(false)} /> : null}
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="space-y-5">
          <Card title={t("aboutTitle")}>
            <div className="space-y-4">
              <Text label={t("description")} value={deliverable.description} empty={t("noDescription")} />
              <Text label={t("acceptanceCriteria")} value={deliverable.acceptance_criteria} empty={t("noCriteria")} />
            </div>
          </Card>
          {/* A reviewer reads what was submitted, then decides. */}
          {rights.review ? (
            <>
              <Submissions deliverable={deliverable} />
              <ReviewPanel deliverable={deliverable} />
            </>
          ) : null}
          <ProgressSlider deliverable={deliverable} />
          <Milestones deliverable={deliverable} />
          {rights.submit ? <SubmitForm deliverable={deliverable} /> : null}
          {rights.review ? null : <Submissions deliverable={deliverable} />}
          <DeliverableStock deliverableId={deliverable.id} />
          <Comments deliverable={deliverable} />
        </div>
        <div className="space-y-5">
          <Context deliverable={deliverable} />
          <Assignments deliverable={deliverable} />
          <Dependencies deliverable={deliverable} />
          <Relief deliverable={deliverable} />
          <Blockers deliverable={deliverable} />
          <ActivityTimeline deliverable={deliverable.id} />
        </div>
      </div>
    </div>
  );
}

/** The three dimensions side by side, never merged (guide §1.3), then the Work Order and the members. */
function Summary({ deliverable }: { deliverable: DeliverableDetail }) {
  const t = useTranslations("Deliverables");
  const tWorkflow = useTranslations("Workflow");
  const workOrder = deliverable.work_order;
  const proposal = isProposal(deliverable.proposal_status);
  return (
    <SummaryCard
      className={cn(proposal && proposalOutline)}
      states={
        <>
          <Detail label={t("workflowStatus")}>
            <DeliverableStatusBadge status={deliverable.status ?? "draft"} />
          </Detail>
          <Detail label={t("dependencyState")}>
            <DependencyStateBadge state={deliverable.dep_state ?? "no_blocking_dependencies"} />
          </Detail>
          <Detail label={t("executionState")}>
            <ExecutionStateBadge state={deliverable.execution_state ?? "normal"} />
          </Detail>
        </>
      }
      progress={proposal ? null : (deliverable.progress ?? 0)}
      progressLabel={tWorkflow("progress")}
      noProgress={tWorkflow("planningProgress")}
    >
      <Detail label={t("workOrder")} className="lg:col-span-2">
        <Link href={`/work/orders/${workOrder.id}`} className="text-navy hover:text-racing">
          <bdi>{endName(workOrder)}</bdi>
        </Link>
      </Detail>
      {workOrder.project ? (
        <Detail label={tWorkflow("entity.project")}>
          <bdi>{workOrder.project.name}</bdi>
        </Detail>
      ) : null}
      <Detail label={t("members")}>
        {deliverable.assignees.length === 0 ? (
          <span className="font-normal text-muted">{t("assignmentsNone")}</span>
        ) : (
          deliverable.assignees.map((member) => memberName(member)).join(", ")
        )}
      </Detail>
    </SummaryCard>
  );
}

function Text({ label, value, empty }: { label: string; value: string | undefined; empty: string }) {
  return (
    <div className="space-y-1">
      <h3 className="text-xs text-muted">{label}</h3>
      {value ? (
        <p dir="auto" className="max-w-prose text-sm leading-relaxed whitespace-pre-line text-ink rtl:text-right">
          {value}
        </p>
      ) : (
        <p className="text-sm text-muted">{empty}</p>
      )}
    </div>
  );
}

/** Deadlines (the original never hidden), and weight and points only when the API sends them (guide §2.1). */
function Context({ deliverable }: { deliverable: DeliverableDetail }) {
  const t = useTranslations("Deliverables");
  const tWorkflow = useTranslations("Workflow");
  const { day } = useDates();
  const shifted = !!deliverable.effective_deadline && deliverable.effective_deadline !== deliverable.original_deadline;
  return (
    <Card title={t("deadlinesTitle")}>
      <dl className="grid grid-cols-2 gap-x-5 gap-y-3">
        {deliverable.subsystem ? (
          <Detail label={t("subsystem")}>
            {subsystemLabel(deliverable.subsystem.name, deliverable.work_order.project?.name)}
          </Detail>
        ) : null}
        {deliverable.lifecycle_step ? (
          <Detail label={t("lifecycleStep")}>
            {deliverable.lifecycle_step.step_order}. {deliverable.lifecycle_step.name}
          </Detail>
        ) : null}
        {deliverable.start_date ? <Detail label={t("startDate")}>{day(deliverable.start_date)}</Detail> : null}
        <Detail label={tWorkflow("originalDeadline")}>
          {deliverable.original_deadline ? day(deliverable.original_deadline) : t("noDeadline")}
        </Detail>
        {shifted ? (
          <>
            <Detail label={tWorkflow("effectiveDeadline")}>{day(deliverable.effective_deadline)}</Detail>
            {deliverable.relief_days ? (
              <Detail label={t("reliefTitle")}>{tWorkflow("reliefDays", { days: deliverable.relief_days })}</Detail>
            ) : null}
          </>
        ) : null}
        {deliverable.weight != null && deliverable.weight !== "" ? (
          <Detail label={t("weight")}>{t("weightValue", { value: decimal(deliverable.weight) })}</Detail>
        ) : null}
        {deliverable.allocated_points != null ? (
          <Detail label={t("allocatedPoints")}>{decimal(deliverable.allocated_points)}</Detail>
        ) : null}
      </dl>
    </Card>
  );
}
