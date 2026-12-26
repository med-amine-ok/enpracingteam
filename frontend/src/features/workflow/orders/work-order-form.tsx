"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useMembers } from "@/features/members/use-members";
import { useSubsystemsList } from "@/features/subsystems/queries";
import { subsystemLabel } from "@/features/subsystems/subsystem-label";
import { useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import {
  PRIORITIES,
  createWorkOrder,
  updateWorkOrder,
  type Priority,
  type WorkOrderChange,
  type WorkOrderDetail,
} from "../api";
import { refreshWorkflow, useSeasons, useWorkMe, useWorkProjects } from "../queries";
import { WorkflowHeader } from "../workflow-header";
import { TextArea, isLocked, memberName, useDepartments } from "./shared";
import { SmallJobTermsFields, termsBody, termsOf, useTermsProblem } from "./small-job-form";

type Details = {
  project: string;
  subsystem: string;
  title: string;
  description: string;
  objectives: string;
  justification: string;
  effort: string;
  priority: Priority | "";
  coordinator: string;
};

function detailsOf(order?: WorkOrderDetail): Details {
  return {
    project: order?.project?.id ? String(order.project.id) : "",
    subsystem: order?.subsystem?.id ? String(order.subsystem.id) : "",
    title: order?.title ?? "",
    description: order?.description ?? "",
    objectives: order?.objectives ?? "",
    justification: order?.justification ?? "",
    effort: order?.estimated_effort_units ?? "",
    priority: (order?.priority || "") as Priority | "",
    coordinator: order?.coordinator?.id ? String(order.coordinator.id) : "",
  };
}

function bodyOf(details: Details) {
  return {
    project: details.project ? Number(details.project) : null,
    subsystem: details.subsystem ? Number(details.subsystem) : null,
    title: details.title.trim(),
    description: details.description,
    objectives: details.objectives,
    justification: details.justification,
    estimated_effort_units: details.effort.trim() || null,
    priority: details.priority,
    coordinator: details.coordinator ? Number(details.coordinator) : null,
  };
}

/** The fields a Work Order shares between its creation and its edition. */
function DetailFields({
  details,
  onChange,
  season,
  departmentId,
  isTechnicalDepartment,
}: {
  details: Details;
  onChange: (details: Details) => void;
  season: number | null;
  departmentId?: number | null;
  isTechnicalDepartment?: boolean;
}) {
  const t = useTranslations("WorkOrders");
  const tFlow = useTranslations("Workflow");
  const projects = useWorkProjects(season ?? undefined);
  const subsystems = useSubsystemsList(
    {
      ...(departmentId ? { org_unit: departmentId } : {}),
      // A program lists the subsystems of its parts too: only its own are accepted here.
      ...(details.project ? { project: Number(details.project), direct_only: true } : {}),
    },
    Boolean(isTechnicalDepartment && departmentId),
  );
  const members = useMembers();
  const set = (patch: Partial<Details>) => onChange({ ...details, ...patch });
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label={t("projectOptional")}
          value={details.project}
          onChange={(e) => set({ project: e.target.value, subsystem: "" })}
        >
          <option value="">{t("noProject")}</option>
          {(projects.data ?? []).map((project) => (
            <option key={project.id} value={project.id}>
              {project.name}
            </option>
          ))}
        </SelectField>
        {isTechnicalDepartment ? (
          <SelectField
            label={t("subsystemOptional")}
            value={details.subsystem}
            onChange={(e) => set({ subsystem: e.target.value })}
          >
            <option value="">{t("noSubsystem")}</option>
            {(subsystems.data ?? []).map((sub) => (
              <option key={sub.id} value={sub.id}>
                {details.project ? sub.name : subsystemLabel(sub.name, sub.project.name)}
              </option>
            ))}
          </SelectField>
        ) : null}
      </div>
      <TextField
        label={t("titleColumn")}
        required
        maxLength={255}
        value={details.title}
        onChange={(event) => set({ title: event.target.value })}
      />
      <TextArea
        label={t("description")}
        value={details.description}
        onChange={(value) => set({ description: value })}
      />
      <TextArea
        label={t("objectives")}
        hint={t("objectivesHint")}
        value={details.objectives}
        onChange={(value) => set({ objectives: value })}
      />
      <TextArea
        label={t("justification")}
        value={details.justification}
        onChange={(value) => set({ justification: value })}
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label={t("effort")}
          type="number"
          min={0}
          step="0.5"
          inputMode="decimal"
          valueDir="ltr"
          value={details.effort}
          onChange={(event) => set({ effort: event.target.value })}
        />
        <SelectField
          label={t("priority")}
          value={details.priority}
          onChange={(event) => set({ priority: event.target.value as Priority | "" })}
        >
          <option value="">{t("noPriority")}</option>
          {PRIORITIES.map((value) => (
            <option key={value} value={value}>
              {tFlow(`priority.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("coordinatorOptional")}
          value={details.coordinator}
          onChange={(event) => set({ coordinator: event.target.value })}
        >
          <option value="">{t("noCoordinator")}</option>
          {(members.data ?? [])
            .filter((member) => member.status === "active" || String(member.id) === details.coordinator)
            .sort((a, b) => memberName(a).localeCompare(memberName(b)))
            .map((member) => (
              <option key={member.id} value={member.id}>
                {memberName(member)}
              </option>
            ))}
        </SelectField>
      </div>
      <p className="text-xs text-muted">{t("coordinatorHint")}</p>
    </>
  );
}

/** A new Work Order: official when the viewer heads its department, a proposal to the Head otherwise (§3.1).
 * ?project= (from a project's page): already chosen. */
export function NewWorkOrder() {
  const t = useTranslations("WorkOrders");
  const tErrors = useTranslations("Errors");
  const router = useRouter();
  const queryClient = useQueryClient();
  const me = useWorkMe();
  const seasons = useSeasons();
  const { departments } = useDepartments();
  const [seasonChoice, setSeasonChoice] = useState<string | null>(null);
  const [department, setDepartment] = useState("");
  const params = useSearchParams();
  const [chosen, setDetails] = useState<Details>(() => ({ ...detailsOf(), project: params.get("project") ?? "" }));
  const season = seasonChoice ?? (me.data?.current_season ? String(me.data.current_season.id) : "");
  // Only a project of the chosen season is offered, and kept.
  const projects = useWorkProjects(season ? Number(season) : undefined);
  const details = projects.data?.some((item) => String(item.id) === chosen.project)
    ? chosen
    : { ...chosen, project: "" };
  const selectedDept = departments.find((unit) => String(unit.id) === department);
  const isTechDept = selectedDept?.type === "technical_department";
  const heads =
    !!department && (!!me.data?.is_club_admin || !!me.data?.headed_department_ids?.includes(Number(department)));

  const save = useMutation({
    mutationFn: (submit: boolean) =>
      createWorkOrder({ ...bodyOf(details), season: Number(season), department: Number(department), submit }, !heads),
    onSuccess: async (created) => {
      await refreshWorkflow(queryClient);
      router.replace(`/work/orders/${created.id}`);
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    save.mutate(true);
  }

  if (!me.data && !me.isError) {
    return <LinesPlaceholder lines={4} />;
  }

  return (
    <PageShell>
      <BackLink href="/work/orders">{t("backToList")}</BackLink>
      <WorkflowHeader current="workOrders" title={t("newTitle")} description={t("newIntro")} />
      <Card className="max-w-3xl">
        <form onSubmit={submit} className="space-y-5">
          {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField label={t("season")} required value={season} onChange={(e) => setSeasonChoice(e.target.value)}>
              <option value="" disabled>
                {t("chooseSeason")}
              </option>
              {(seasons.data ?? []).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </SelectField>
            <SelectField
              label={t("department")}
              required
              value={department}
              onChange={(event) => setDepartment(event.target.value)}
            >
              <option value="" disabled>
                {t("chooseDepartment")}
              </option>
              {departments.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                </option>
              ))}
            </SelectField>
          </div>
          {department ? (
            <Alert tone={heads ? "success" : "info"}>{heads ? t("createsOfficial") : t("createsProposal")}</Alert>
          ) : null}
          <DetailFields
            details={details}
            onChange={setDetails}
            season={season ? Number(season) : null}
            departmentId={department ? Number(department) : null}
            isTechnicalDepartment={isTechDept}
          />
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="ghost" onClick={() => router.back()} disabled={save.isPending}>
              {t("cancel")}
            </Button>
            {department && !heads ? (
              <Button
                variant="secondary"
                disabled={!details.title.trim() || !season || save.isPending}
                loading={save.isPending && save.variables === false}
                onClick={() => save.mutate(false)}
              >
                {t("saveDraft")}
              </Button>
            ) : null}
            <Button
              type="submit"
              disabled={!department || !season || save.isPending}
              loading={save.isPending && save.variables !== false}
            >
              {department && !heads ? t("submitProposal") : t("create")}
            </Button>
          </div>
        </form>
      </Card>
    </PageShell>
  );
}

/** Editing the details: the Head (also before deciding on a proposal), the author while it is not decided. */
export function EditWorkOrder({ order, onDone }: { order: WorkOrderDetail; onDone: () => void }) {
  const t = useTranslations("WorkOrders");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [details, setDetails] = useState<Details>(detailsOf(order));
  const [reason, setReason] = useState("");
  // A proposed small job: its person, dates and criteria are corrected here too.
  const [terms, setTerms] = useState(order.small_job ? termsOf(order.small_job) : null);
  const [problem, setProblem] = useState("");
  const problemOf = useTermsProblem();
  const locked = isLocked(order.status);
  const save = useMutation({
    mutationFn: () => {
      const body: WorkOrderChange = {
        ...bodyOf(details),
        ...(terms ? { small_job: termsBody(terms) } : {}),
        ...(reason.trim() ? { reason: reason.trim() } : {}),
      };
      return updateWorkOrder(order.id, body);
    },
    onSuccess: async () => {
      await refreshWorkflow(queryClient);
      onDone();
    },
  });
  return (
    <Card title={t("editTitle")}>
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          const found = terms ? problemOf(terms, details.project ? [] : [t("project")]) : "";
          setProblem(found);
          if (!found) {
            save.mutate();
          }
        }}
      >
        {problem ? (
          <Alert tone="error">{problem}</Alert>
        ) : save.isError ? (
          <Alert tone="error">{errorText(save.error, tErrors)}</Alert>
        ) : null}
        <DetailFields
          details={details}
          onChange={setDetails}
          season={order.season}
          departmentId={order.department.id}
          isTechnicalDepartment={order.department.type === "technical_department"}
        />
        {terms ? <SmallJobTermsFields terms={terms} onChange={setTerms} suggested /> : null}
        {locked ? <TextArea label={t("reason")} rows={2} value={reason} onChange={setReason} /> : null}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onDone} disabled={save.isPending}>
            {t("cancel")}
          </Button>
          <Button type="submit" loading={save.isPending} disabled={!details.title.trim()}>
            {t("save")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
