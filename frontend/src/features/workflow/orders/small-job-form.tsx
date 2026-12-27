"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useMembers } from "@/features/members/use-members";
import { useSubsystemsList } from "@/features/subsystems/queries";
import { subsystemLabel } from "@/features/subsystems/subsystem-label";
import { useRouter } from "@/i18n/navigation";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { BUDGET_TIERS, approveSmallJob, createSmallJob, type SmallJob, type SmallJobWrite } from "../api";
import { refreshWorkflow, useWorkMe, useWorkOrder, useWorkProjects } from "../queries";
import { WorkflowHeader } from "../workflow-header";
import { Modal, TextArea, memberName, useDepartments } from "./shared";

/** Who does it, when, and what "done" means: the only Deliverable of a small job, as typed in a form. */
export type SmallJobTerms = { person: string; start: string; deadline: string; criteria: string };

export function termsOf(job: SmallJob): SmallJobTerms {
  return {
    person: job.person ? String(job.person.id) : "",
    start: job.start_date,
    deadline: job.deadline,
    criteria: job.acceptance_criteria,
  };
}

export function termsBody(terms: SmallJobTerms) {
  return {
    person: Number(terms.person),
    start_date: terms.start,
    deadline: terms.deadline,
    acceptance_criteria: terms.criteria.trim(),
  };
}

type TermName = "person" | "startDate" | "deadline" | "doneMeans";

function missingTerms(terms: SmallJobTerms): TermName[] {
  const missing: TermName[] = [];
  if (!terms.person) missing.push("person");
  if (!terms.start) missing.push("startDate");
  if (!terms.deadline) missing.push("deadline");
  if (!terms.criteria.trim()) missing.push("doneMeans");
  return missing;
}

/** Why the form cannot be sent yet: the empty fields by their names, or dates in the wrong order. */
export function useTermsProblem() {
  const t = useTranslations("WorkOrders");
  return (terms: SmallJobTerms, others: string[] = []) => {
    const missing = [...others, ...missingTerms(terms).map((name) => t(name))];
    if (missing.length > 0) {
      return t("missingFields", { fields: missing.join(", ") });
    }
    return terms.deadline < terms.start ? t("deadlineBeforeStart") : "";
  };
}

export function SmallJobTermsFields({
  terms,
  onChange,
  suggested,
}: {
  terms: SmallJobTerms;
  onChange: (terms: SmallJobTerms) => void;
  /** The Head has the final say on the deadline: anybody else suggests one. */
  suggested?: boolean;
}) {
  const t = useTranslations("WorkOrders");
  const members = useMembers();
  const set = (patch: Partial<SmallJobTerms>) => onChange({ ...terms, ...patch });
  return (
    <>
      <SelectField label={t("person")} value={terms.person} onChange={(event) => set({ person: event.target.value })}>
        <option value="">{t("choosePerson")}</option>
        {(members.data ?? [])
          .filter((member) => member.status === "active" || String(member.id) === terms.person)
          .sort((a, b) => memberName(a).localeCompare(memberName(b)))
          .map((member) => (
            <option key={member.id} value={member.id}>
              {memberName(member)}
            </option>
          ))}
      </SelectField>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("startDate")}
          type="date"
          value={terms.start}
          onChange={(event) => set({ start: event.target.value })}
        />
        <TextField
          label={suggested ? t("suggestedDeadline") : t("deadline")}
          type="date"
          value={terms.deadline}
          onChange={(event) => set({ deadline: event.target.value })}
          aria-invalid={(!!terms.start && !!terms.deadline && terms.deadline < terms.start) || undefined}
        />
      </div>
      <TextArea
        label={t("doneMeans")}
        hint={t("doneMeansHint")}
        rows={2}
        value={terms.criteria}
        onChange={(criteria) => set({ criteria })}
      />
    </>
  );
}

function BudgetField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const t = useTranslations("WorkOrders");
  return (
    <SelectField label={t("budgetTier")} value={value} onChange={(event) => onChange(event.target.value)}>
      {BUDGET_TIERS.map((tier) => (
        <option key={tier} value={tier}>
          {t("budgetValue", { tier })}
        </option>
      ))}
    </SelectField>
  );
}

type Initial = { title?: string; person?: string; deadline?: string; department?: string; project?: string };

/** A whole small job on one short form. `save` sends it: to the work orders, or to the meeting it comes from. */
export function SmallJobForm<Saved>({
  initial = {},
  save,
  onSaved,
  onCancel,
}: {
  initial?: Initial;
  save: (body: SmallJobWrite) => Promise<Saved>;
  onSaved: (saved: Saved) => Promise<unknown> | void;
  onCancel: () => void;
}) {
  const t = useTranslations("WorkOrders");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const me = useWorkMe();
  const { departments } = useDepartments();
  const projects = useWorkProjects(me.data?.current_season?.id);
  const [title, setTitle] = useState(initial.title ?? "");
  const [projectChoice, setProject] = useState(initial.project ?? "");
  const [departmentChoice, setDepartment] = useState(initial.department ?? "");
  const [subsystem, setSubsystem] = useState("");
  const [budget, setBudget] = useState("1");
  const [problem, setProblem] = useState("");
  const [terms, setTerms] = useState<SmallJobTerms>(() => ({
    person: initial.person ?? "",
    start: clubToday(new Date()),
    deadline: initial.deadline ?? "",
    criteria: "",
  }));
  const problemOf = useTermsProblem();

  // A project given by the address counts only if it is one of the season's, as offered in the list.
  const project = projects.data?.some((item) => String(item.id) === projectChoice) ? projectChoice : "";
  // A department suggested by the meeting counts only if it is one that takes work.
  const chosen = departments.find((unit) => String(unit.id) === departmentChoice);
  const department = chosen ? String(chosen.id) : "";
  const isTechnical = chosen?.type === "technical_department";
  const subsystems = useSubsystemsList(
    {
      ...(chosen ? { org_unit: chosen.id } : {}),
      ...(project ? { project: Number(project), direct_only: true } : {}),
    },
    isTechnical && !!project,
  );
  const heads = !!chosen && (!!me.data?.is_club_admin || !!me.data?.headed_department_ids?.includes(chosen.id));
  const setsBudget = heads && !!me.data?.sets_budgets;

  const send = useMutation({
    mutationFn: () =>
      save({
        title: title.trim(),
        project: Number(project),
        department: Number(department),
        ...(subsystem ? { subsystem: Number(subsystem) } : {}),
        ...(setsBudget ? { budget_tier: Number(budget) } : {}),
        ...termsBody(terms),
      }),
    onSuccess: async (saved) => {
      await refreshWorkflow(queryClient);
      await onSaved(saved);
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = problemOf(terms, [
      ...(title.trim() ? [] : [t("titleColumn")]),
      ...(project ? [] : [t("project")]),
      ...(department ? [] : [t("department")]),
    ]);
    setProblem(found);
    if (!found) {
      send.mutate();
    }
  }

  if (me.isError) {
    return <LoadError error={me.error} />;
  }
  if (!me.data) {
    return <LinesPlaceholder lines={4} />;
  }
  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <TextField
        label={t("titleColumn")}
        maxLength={255}
        value={title}
        onChange={(event) => setTitle(event.target.value)}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label={t("project")}
          value={project}
          onChange={(event) => {
            setProject(event.target.value);
            setSubsystem("");
          }}
        >
          <option value="">{t("chooseProject")}</option>
          {(projects.data ?? []).map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("department")}
          value={department}
          onChange={(event) => {
            setDepartment(event.target.value);
            setSubsystem("");
          }}
        >
          <option value="">{t("chooseDepartment")}</option>
          {departments.map((unit) => (
            <option key={unit.id} value={unit.id}>
              {unit.name}
            </option>
          ))}
        </SelectField>
      </div>
      {isTechnical && project ? (
        <SelectField
          label={t("subsystemOptional")}
          value={subsystem}
          onChange={(event) => setSubsystem(event.target.value)}
        >
          <option value="">{t("noSubsystem")}</option>
          {(subsystems.data ?? []).map((item) => (
            <option key={item.id} value={item.id}>
              {subsystemLabel(item.name, item.project.name)}
            </option>
          ))}
        </SelectField>
      ) : null}
      {chosen ? (
        <Alert tone={heads ? "success" : "info"}>{heads ? t("smallJobOfficial") : t("smallJobProposal")}</Alert>
      ) : null}
      <SmallJobTermsFields terms={terms} onChange={setTerms} suggested={!!chosen && !heads} />
      {setsBudget ? <BudgetField value={budget} onChange={setBudget} /> : null}
      {problem ? (
        <Alert tone="error">{problem}</Alert>
      ) : send.isError ? (
        <Alert tone="error">{errorText(send.error, tErrors)}</Alert>
      ) : null}
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="ghost" onClick={onCancel} disabled={send.isPending}>
          {t("cancel")}
        </Button>
        <Button type="submit" loading={send.isPending}>
          {chosen && !heads ? t("submitProposal") : t("smallJobCreate")}
        </Button>
      </div>
    </form>
  );
}

/** ?project= (from a project's page): already chosen. */
export function NewSmallJob() {
  const t = useTranslations("WorkOrders");
  const router = useRouter();
  const params = useSearchParams();
  return (
    <PageShell>
      <BackLink href="/work/orders">{t("backToList")}</BackLink>
      <WorkflowHeader current="workOrders" title={t("smallJobTitle")} description={t("smallJobIntro")} />
      <Card className="max-w-3xl">
        <SmallJobForm
          initial={{ project: params.get("project") ?? "" }}
          save={createSmallJob}
          onSaved={(created) => router.replace(`/work/orders/${created.id}`)}
          onCancel={() => router.back()}
        />
      </Card>
    </PageShell>
  );
}

/** Approving a small job makes it official and starts it: the Head confirms, or changes, what was proposed. */
export function ApproveSmallJobDialog({
  orderId,
  title,
  onClose,
}: {
  orderId: number;
  title: string;
  onClose: () => void;
}) {
  const t = useTranslations("WorkOrders");
  const order = useWorkOrder(orderId);
  return (
    <Modal title={t("approveDeliverableTitle", { title })} onClose={onClose}>
      {order.error ? (
        <LoadError error={order.error} />
      ) : !order.data?.small_job ? (
        <LinesPlaceholder lines={4} />
      ) : (
        <ApproveSmallJobForm
          orderId={orderId}
          job={order.data.small_job}
          // Absent for a Head who may not see budgets (guide §2.1): nothing about it is shown then.
          setsBudget={"budget_tier" in order.data}
          onClose={onClose}
        />
      )}
    </Modal>
  );
}

function ApproveSmallJobForm({
  orderId,
  job,
  setsBudget,
  onClose,
}: {
  orderId: number;
  job: SmallJob;
  setsBudget: boolean;
  onClose: () => void;
}) {
  const t = useTranslations("WorkOrders");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [terms, setTerms] = useState(() => termsOf(job));
  const [budget, setBudget] = useState("1");
  const [note, setNote] = useState("");
  const [problem, setProblem] = useState("");
  const problemOf = useTermsProblem();
  const approve = useMutation({
    mutationFn: () =>
      approveSmallJob(orderId, {
        ...termsBody(terms),
        ...(setsBudget ? { budget_tier: Number(budget) } : {}),
        note: note.trim(),
      }),
    onSuccess: async () => {
      onClose();
      await refreshWorkflow(queryClient);
    },
  });
  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        const found = problemOf(terms);
        setProblem(found);
        if (!found) {
          approve.mutate();
        }
      }}
    >
      <p className="text-sm text-muted">{t("approveSmallJobHint")}</p>
      <SmallJobTermsFields terms={terms} onChange={setTerms} />
      {setsBudget ? <BudgetField value={budget} onChange={setBudget} /> : null}
      <TextArea label={t("decisionNote")} rows={2} value={note} onChange={setNote} />
      {problem ? (
        <Alert tone="error">{problem}</Alert>
      ) : approve.isError ? (
        <Alert tone="error">{errorText(approve.error, tErrors)}</Alert>
      ) : null}
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose} disabled={approve.isPending}>
          {t("cancel")}
        </Button>
        <Button type="submit" loading={approve.isPending}>
          {t("approveAndStart")}
        </Button>
      </div>
    </form>
  );
}
