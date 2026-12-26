"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Target } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { GOAL_STATUSES, changeGoal, createGoal, type Goal, type GoalStatus } from "./api";
import { EngagementHeader, GoalStatusBadge, ProgressBar, panelClass, personName, useDay } from "./engagement-parts";
import { refreshEngagement, useFollowedMembers, useGoals, useLeads } from "./queries";

/** The goals of the season: set by a member's department head, moved forward by the member, assessed by the head. */
export function ObjectivesPage() {
  const t = useTranslations("Engagement");
  const tErrors = useTranslations("Errors");
  const me = useMe();
  const leads = useLeads();
  const goals = useGoals();
  const [adding, setAdding] = useState(false);
  const mine = goals.data?.filter((goal) => goal.member.id === me.data?.id) ?? [];
  const team = goals.data?.filter((goal) => goal.member.id !== me.data?.id) ?? [];

  return (
    <PageShell>
      <EngagementHeader current="objectives">
        {leads && !adding ? (
          <Button onClick={() => setAdding(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("setGoal")}
          </Button>
        ) : null}
      </EngagementHeader>
      {adding ? <GoalForm onDone={() => setAdding(false)} /> : null}
      {goals.isError ? <Alert tone="error">{errorText(goals.error, tErrors)}</Alert> : null}
      <Card flush title={t("myGoalsTitle")} description={t("myGoalsIntro")}>
        {!goals.data ? (
          <div className="p-4 sm:p-5">
            <LinesPlaceholder lines={2} />
          </div>
        ) : mine.length === 0 ? (
          <EmptyState className="border-0" icon={<Target />} title={t("noGoals")} />
        ) : (
          <ul className="divide-y divide-line">
            {mine.map((goal) => (
              <GoalRow key={goal.id} goal={goal} flush />
            ))}
          </ul>
        )}
      </Card>
      {leads ? (
        <Card flush title={t("teamGoalsTitle")}>
          {!goals.data ? (
            <div className="p-4 sm:p-5">
              <LinesPlaceholder lines={2} />
            </div>
          ) : team.length === 0 ? (
            <EmptyState className="border-0" icon={<Target />} title={t("noTeamGoals")} />
          ) : (
            <ul className="divide-y divide-line">
              {team.map((goal) => (
                <GoalRow key={goal.id} goal={goal} showMember flush />
              ))}
            </ul>
          )}
        </Card>
      ) : null}
    </PageShell>
  );
}

/** `flush`: a row of a list that runs from edge to edge; otherwise the goal has its own frame (the member's sheet). */
export function GoalRow({
  goal,
  showMember = false,
  flush = false,
}: {
  goal: Goal;
  showMember?: boolean;
  flush?: boolean;
}) {
  const t = useTranslations("Engagement");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const day = useDay();
  const [open, setOpen] = useState(false);
  const [progress, setProgress] = useState(String(goal.progress));
  const [status, setStatus] = useState<GoalStatus>(goal.status);
  const [note, setNote] = useState(goal.permissions.assess ? goal.assessment_note : goal.member_note);
  const save = useMutation({
    mutationFn: () =>
      changeGoal(
        goal.id,
        goal.permissions.assess
          ? { progress: Number(progress), status, assessment_note: note.trim() }
          : { progress: Number(progress), member_note: note.trim() },
      ),
    onSuccess: async () => {
      setOpen(false);
      await refreshEngagement(queryClient);
    },
  });
  const valid = progress !== "" && Number(progress) >= 0 && Number(progress) <= 100;

  return (
    <li className={cn("space-y-2.5", flush ? "px-4 py-4 sm:px-5" : "rounded-md border border-line p-3 sm:p-4")}>
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1.5">
        <div className="min-w-0 flex-1 basis-56 space-y-0.5">
          <p dir="auto" className="font-semibold break-words text-navy rtl:text-right">
            {goal.title}
          </p>
          {showMember ? (
            <Link
              href={`/members/${goal.member.id}`}
              className="text-sm text-muted underline-offset-2 hover:text-racing hover:underline"
            >
              <bdi>{personName(goal.member)}</bdi>
            </Link>
          ) : null}
        </div>
        <GoalStatusBadge status={goal.status} />
      </div>
      <ProgressBar value={goal.progress} label={t("progressOf", { title: goal.title })} />
      {goal.description ? (
        <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
          {goal.description}
        </p>
      ) : null}
      <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
        {goal.measure ? (
          <div>
            <dt className="inline">{t("measure")} </dt>
            <dd dir="auto" className="inline font-medium text-ink">
              {goal.measure}
            </dd>
          </div>
        ) : null}
        {goal.due_date ? (
          <div>
            <dt className="inline">{t("dueDate")} </dt>
            <dd className="inline font-medium text-ink">{day(goal.due_date)}</dd>
          </div>
        ) : null}
        <div>
          <dt className="inline">{t("setBy")} </dt>
          <dd className="inline font-medium text-ink">{personName(goal.set_by)}</dd>
        </div>
      </dl>
      {goal.member_note ? (
        <p dir="auto" className="text-sm break-words text-muted rtl:text-right">
          {t("memberNote", { note: goal.member_note })}
        </p>
      ) : null}
      {goal.assessment_note ? <Alert tone="info">{t("assessmentNote", { note: goal.assessment_note })}</Alert> : null}
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      {!open && (goal.permissions.progress || goal.permissions.assess) ? (
        <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
          {t(goal.permissions.assess ? "assess" : "updateProgress")}
        </Button>
      ) : null}
      {open ? (
        <form
          className={panelClass}
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            if (valid) {
              save.mutate();
            }
          }}
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField
              label={t("progressLabel")}
              type="number"
              min={0}
              max={100}
              step={5}
              value={progress}
              onChange={(event) => setProgress(event.target.value)}
            />
            {goal.permissions.assess ? (
              <SelectField
                label={t("statusLabel")}
                value={status}
                onChange={(event) => setStatus(event.target.value as GoalStatus)}
              >
                {GOAL_STATUSES.map((value) => (
                  <option key={value} value={value}>
                    {t(`goalStatus.${value}`)}
                  </option>
                ))}
              </SelectField>
            ) : null}
          </div>
          <TextArea
            label={t(goal.permissions.assess ? "assessmentLabel" : "memberNoteLabel")}
            rows={2}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="sm" disabled={!valid} loading={save.isPending}>
              {t("save")}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
              {t("cancel")}
            </Button>
          </div>
        </form>
      ) : null}
    </li>
  );
}

/** A head sets a goal of one of their members for the season, never their own. */
export function GoalForm({ onDone }: { onDone: () => void }) {
  const t = useTranslations("Engagement");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const members = useFollowedMembers();
  const [member, setMember] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [measure, setMeasure] = useState("");
  const [dueDate, setDueDate] = useState("");
  const save = useMutation({
    mutationFn: () =>
      createGoal({
        member_id: Number(member),
        title: title.trim(),
        description: description.trim(),
        measure: measure.trim(),
        due_date: dueDate || null,
      }),
    onSuccess: async () => {
      await refreshEngagement(queryClient);
      onDone();
    },
  });
  const ready = member !== "" && title.trim() !== "";

  return (
    <Card title={t("newGoalTitle")} description={t("newGoalIntro")}>
      <form
        className="space-y-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (ready) {
            save.mutate();
          }
        }}
      >
        {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
        <SelectField label={t("memberLabel")} value={member} onChange={(event) => setMember(event.target.value)}>
          <option value="">{t("chooseMember")}</option>
          {(members.data ?? []).map((person) => (
            <option key={person.id} value={person.id}>
              {personName(person)}
            </option>
          ))}
        </SelectField>
        <TextField label={t("goalLabel")} value={title} onChange={(event) => setTitle(event.target.value)} />
        <TextArea
          label={t("descriptionLabel")}
          rows={2}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label={t("measureLabel")} value={measure} onChange={(event) => setMeasure(event.target.value)} />
          <TextField
            label={t("dueDateLabel")}
            type="date"
            value={dueDate}
            onChange={(event) => setDueDate(event.target.value)}
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" size="sm" disabled={!ready} loading={save.isPending}>
            {t("sendGoal")}
          </Button>
          <Button size="sm" variant="ghost" onClick={onDone}>
            {t("cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
