"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, Zap } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useCallback, useMemo, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { useMembers } from "@/features/members/use-members";
import { ProposalBadge } from "@/features/workflow/badges";
import { Modal } from "@/features/workflow/orders/shared";
import { SmallJobForm } from "@/features/workflow/orders/small-job-form";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  actionToSmallJob,
  addAction,
  addDecision,
  changeAction,
  deleteDecision,
  saveMinutes,
  type MeetingAction,
  type MeetingDetail,
} from "./api";
import { meetingKeys, refreshMeetings } from "./queries";

/** Whether there is anything of it to show: always for who runs the session, else once something is written. */
export function hasMinutes(meeting: MeetingDetail) {
  return (
    meeting.permissions.run ||
    !!meeting.minutes_published_at ||
    meeting.decisions.length > 0 ||
    meeting.actions.length > 0
  );
}

/** The minutes, the decisions taken and the actions to follow: written by who runs the session. */
export function MeetingMinutes({ meeting }: { meeting: MeetingDetail }) {
  const run = meeting.permissions.run;
  const published = !!meeting.minutes_published_at;
  if (!hasMinutes(meeting)) {
    return null;
  }
  return (
    <>
      {run || published ? <Minutes meeting={meeting} /> : null}
      <Decisions meeting={meeting} />
      <Actions meeting={meeting} />
    </>
  );
}

function Minutes({ meeting }: { meeting: MeetingDetail }) {
  const t = useTranslations("Meetings");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const queryClient = useQueryClient();
  const [text, setText] = useState(meeting.minutes);
  const save = useMutation({
    mutationFn: (publish: boolean) => saveMinutes(meeting.id, text, publish),
    onSuccess: async (saved) => {
      queryClient.setQueryData(meetingKeys.detail(meeting.id), saved);
      await refreshMeetings(queryClient);
    },
  });
  const published = meeting.minutes_published_at;

  return (
    <Card
      title={t("minutesTitle")}
      description={
        published
          ? t("publishedOn", {
              date: format.dateTime(new Date(published), { dateStyle: "medium", numberingSystem: "latn" }),
            })
          : undefined
      }
    >
      {meeting.permissions.run ? (
        <form
          className="space-y-3"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            save.mutate(false);
          }}
        >
          {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
          <TextArea
            label={t("minutesTitle")}
            hideLabel
            rows={8}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant="secondary" size="sm" loading={save.isPending && !save.variables}>
              {t("saveMinutes")}
            </Button>
            {!published ? (
              <Button size="sm" onClick={() => save.mutate(true)} loading={save.isPending && !!save.variables}>
                {t("publishMinutes")}
              </Button>
            ) : null}
          </div>
        </form>
      ) : (
        <p dir="auto" className="max-w-4xl text-sm leading-relaxed whitespace-pre-line text-ink rtl:text-right">
          {meeting.minutes}
        </p>
      )}
    </Card>
  );
}

function Decisions({ meeting }: { meeting: MeetingDetail }) {
  const t = useTranslations("Meetings");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const refresh = () => refreshMeetings(queryClient);
  const add = useMutation({
    mutationFn: () => addDecision(meeting.id, text.trim()),
    onSuccess: async () => {
      setText("");
      await refresh();
    },
  });
  const remove = useMutation({ mutationFn: (id: number) => deleteDecision(meeting.id, id), onSuccess: refresh });
  const run = meeting.permissions.run;
  if (!run && meeting.decisions.length === 0) {
    return null;
  }
  const error = add.error ?? remove.error;

  return (
    <Card title={t("decisionsTitle", { count: meeting.decisions.length, shown: String(meeting.decisions.length) })}>
      <div className="space-y-4">
        {error ? <Alert tone="error">{errorText(error, tErrors)}</Alert> : null}
        {meeting.decisions.length === 0 ? (
          <p className="text-sm text-muted">{t("noDecisions")}</p>
        ) : (
          <ol className="divide-y divide-line">
            {meeting.decisions.map((decision, index) => (
              <li key={decision.id} className="flex items-start gap-3 py-2.5 text-sm text-ink first:pt-0 last:pb-0">
                <span
                  className="w-5 shrink-0 text-center font-display text-lg leading-none font-bold text-navy tabular-nums"
                  aria-hidden="true"
                >
                  {index + 1}
                </span>
                <span dir="auto" className="min-w-0 flex-1 break-words whitespace-pre-line rtl:text-right">
                  {decision.text}
                </span>
                {run ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => remove.mutate(decision.id)}
                    aria-label={t("removeDecision")}
                    className="-my-1.5 w-9 px-0"
                  >
                    <Trash2 className="size-4" aria-hidden="true" />
                  </Button>
                ) : null}
              </li>
            ))}
          </ol>
        )}
        {run ? (
          <form
            className="flex flex-wrap items-end gap-3 border-t border-line pt-4"
            onSubmit={(event) => {
              event.preventDefault();
              if (text.trim()) {
                add.mutate();
              }
            }}
          >
            <div className="min-w-0 flex-1 basis-52">
              <TextField label={t("newDecision")} value={text} onChange={(event) => setText(event.target.value)} />
            </div>
            <Button type="submit" variant="secondary" disabled={!text.trim()} loading={add.isPending}>
              <Plus className="size-4" aria-hidden="true" />
              {t("addDecision")}
            </Button>
          </form>
        ) : null}
      </div>
    </Card>
  );
}

function Actions({ meeting }: { meeting: MeetingDetail }) {
  const t = useTranslations("Meetings");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const members = useMembers();
  const [description, setDescription] = useState("");
  const [responsible, setResponsible] = useState("");
  const [due, setDue] = useState("");
  // A council's actions go only to the people it invites, and to who runs it (the API refuses anybody else).
  const council = meeting.kind === "council";
  const people = useMemo(
    () =>
      (members.data ?? [])
        .filter((member) => member.status !== "alumni")
        .filter(
          (member) =>
            !council ||
            member.id === meeting.organiser.id ||
            meeting.attendances.some((attendance) => attendance.member.id === member.id),
        )
        .sort((a, b) => `${a.first_name} ${a.last_name}`.localeCompare(`${b.first_name} ${b.last_name}`)),
    [members.data, council, meeting.organiser.id, meeting.attendances],
  );
  const add = useMutation({
    mutationFn: () =>
      addAction(meeting.id, {
        description: description.trim(),
        responsible_id: responsible ? Number(responsible) : null,
        due_date: due || null,
      }),
    onSuccess: async () => {
      setDescription("");
      setResponsible("");
      setDue("");
      await refreshMeetings(queryClient);
    },
  });
  const run = meeting.permissions.run;
  if (!run && meeting.actions.length === 0) {
    return null;
  }

  return (
    <Card title={t("actionsTitle", { count: meeting.actions.length, shown: String(meeting.actions.length) })}>
      <div className="space-y-4">
        {add.isError ? <Alert tone="error">{errorText(add.error, tErrors)}</Alert> : null}
        {meeting.actions.length === 0 ? (
          <p className="text-sm text-muted">{t("noActions")}</p>
        ) : (
          <ul className="divide-y divide-line">
            {meeting.actions.map((item) => (
              <ActionRow key={item.id} meeting={meeting} item={item} />
            ))}
          </ul>
        )}
        {run ? (
          <form
            className="space-y-4 border-t border-line pt-4"
            onSubmit={(event) => {
              event.preventDefault();
              if (description.trim()) {
                add.mutate();
              }
            }}
          >
            <TextArea
              label={t("newAction")}
              rows={2}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField
                label={t("responsibleLabel")}
                value={responsible}
                onChange={(event) => setResponsible(event.target.value)}
              >
                <option value="">{t("choosePerson")}</option>
                {people.map((member) => (
                  <option key={member.id} value={member.id}>
                    {member.first_name} {member.last_name}
                  </option>
                ))}
              </SelectField>
              <TextField
                label={t("dueLabel")}
                type="date"
                valueDir="ltr"
                value={due}
                onChange={(event) => setDue(event.target.value)}
              />
            </div>
            <Button type="submit" variant="secondary" disabled={!description.trim()} loading={add.isPending}>
              <Plus className="size-4" aria-hidden="true" />
              {t("addAction")}
            </Button>
          </form>
        ) : null}
      </div>
    </Card>
  );
}

function ActionRow({ meeting, item }: { meeting: MeetingDetail; item: MeetingAction }) {
  const t = useTranslations("Meetings");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const queryClient = useQueryClient();
  const me = useMe();
  const [converting, setConverting] = useState(false);
  const stopConverting = useCallback(() => setConverting(false), []);
  // Ticked at once; put back if the API refuses.
  const [done, setDone] = useState(item.is_done);
  const run = meeting.permissions.run;
  const mayTick = run || (!!item.responsible && item.responsible.id === me.data?.id);
  const refresh = () => refreshMeetings(queryClient);
  const tick = useMutation({
    mutationFn: (value: boolean) => changeAction(meeting.id, item.id, { is_done: value }),
    onError: (_error, value) => setDone(!value),
    onSuccess: refresh,
  });
  const error = tick.error;
  // What a council decides about a member stays in its session (the API refuses it to everyone).
  const mayConvert = run && meeting.kind !== "council" && !item.work_order;
  const name = item.responsible ? `${item.responsible.first_name} ${item.responsible.last_name}` : t("nobody");

  return (
    <li className="space-y-2 py-3 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-start gap-3">
        <input
          type="checkbox"
          className="mt-0.5 size-4 shrink-0 accent-navy"
          checked={done}
          disabled={!mayTick || tick.isPending}
          onChange={(event) => {
            setDone(event.target.checked);
            tick.mutate(event.target.checked);
          }}
          aria-label={t("doneOf", { action: item.description })}
        />
        <div className="min-w-0 flex-1 space-y-1">
          <p
            dir="auto"
            className={cn(
              "text-sm break-words whitespace-pre-line rtl:text-right",
              done ? "text-muted line-through" : "font-medium text-ink",
            )}
          >
            {item.description}
          </p>
          <p className="text-xs text-muted">
            <bdi>{name}</bdi>
            {item.due_date
              ? ` · ${t("dueOn", {
                  date: format.dateTime(new Date(item.due_date), { dateStyle: "medium", numberingSystem: "latn" }),
                })}`
              : ""}
          </p>
          {item.work_order ? <SmallJobState job={item.work_order} /> : null}
        </div>
        {mayConvert ? (
          <Button variant="secondary" size="sm" onClick={() => setConverting(true)}>
            <Zap className="size-4" aria-hidden="true" />
            {t("makeSmallJob")}
          </Button>
        ) : null}
      </div>
      {error ? <Alert tone="error">{errorText(error, tErrors)}</Alert> : null}
      {converting ? (
        <Modal title={t("makeSmallJob")} onClose={stopConverting}>
          <SmallJobForm
            initial={{
              title: item.description.trim().split("\n")[0].trim().slice(0, 255),
              person: item.responsible ? String(item.responsible.id) : "",
              deadline: item.due_date ?? "",
              department: meeting.org_unit ? String(meeting.org_unit.id) : "",
            }}
            save={(body) => actionToSmallJob(meeting.id, item.id, body)}
            onSaved={async () => {
              stopConverting();
              await refresh();
            }}
            onCancel={stopConverting}
          />
        </Modal>
      ) : null}
    </li>
  );
}

/** The work order the action became: a link for whoever may open it, and its state while it is a proposal. */
function SmallJobState({ job }: { job: NonNullable<MeetingAction["work_order"]> }) {
  const t = useTranslations("Meetings");
  const proposal = job.proposal_status && job.proposal_status !== "approved" ? job.proposal_status : null;
  return (
    <p className="flex flex-wrap items-center gap-2 text-xs">
      {job.can_open ? (
        <Link href={`/work/orders/${job.id}`} className="font-semibold text-navy hover:text-racing hover:underline">
          {t("smallJobLink", { title: job.title })}
        </Link>
      ) : (
        <span className="text-muted">{t("smallJobProposed")}</span>
      )}
      <ProposalBadge status={proposal} />
    </p>
  );
}
