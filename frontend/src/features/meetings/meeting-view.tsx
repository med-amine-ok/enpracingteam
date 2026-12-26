"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Ban, CalendarPlus, Clock, Hand, Pencil, Video } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DateTile } from "@/components/ui/date-tile";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { Fact } from "@/features/workflow/summary-card";
import { errorText } from "@/lib/error-text";
import { safeWebUrl } from "@/lib/links";
import { cn } from "@/lib/utils";
import { EXCUSE_REASONS, askExcuse, cancelMeeting, checkIn, type ExcuseReason, type MeetingDetail } from "./api";
import { googleCalendarUrl } from "./calendar";
import { MeetingAttendance } from "./meeting-attendance";
import { MeetingForm } from "./meeting-form";
import { MeetingMinutes, hasMinutes } from "./meeting-minutes";
import { AttendanceBadge, MeetingBadges, useWhen } from "./meeting-parts";
import { meetingKeys, refreshMeetings, useMeeting } from "./queries";

/** A session: when and where, the viewer's attendance, and for who runs it, the list and the minutes. */
export function MeetingView() {
  const tErrors = useTranslations("Errors");
  const t = useTranslations("Meetings");
  const { id } = useParams<{ id: string }>();
  const meeting = useMeeting(Number(id));
  const [editing, setEditing] = useState(false);

  if (meeting.isError) {
    return (
      <PageShell>
        <BackLink href="/meetings">{t("title")}</BackLink>
        <Alert tone="error">{errorText(meeting.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!meeting.data) {
    return (
      <PageShell>
        <BackLink href="/meetings">{t("title")}</BackLink>
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      </PageShell>
    );
  }
  const data = meeting.data;
  const showList = data.permissions.run || data.attendances.length > 1;
  const people = !!data.my_attendance || showList;
  const record = hasMinutes(data);
  return (
    <PageShell>
      <BackLink href="/meetings">{t("title")}</BackLink>
      {editing ? (
        <Card title={t("editTitle")}>
          <MeetingForm meeting={data} onSaved={() => setEditing(false)} onCancel={() => setEditing(false)} />
        </Card>
      ) : (
        <MeetingSummary meeting={data} onEdit={() => setEditing(true)} />
      )}
      {/* Who is there, beside what was said; one under the other on a small window, or with only one of them. */}
      <div className={cn("grid items-start gap-5", people && record && "xl:grid-cols-[25rem_minmax(0,1fr)]")}>
        {people ? (
          <div className="min-w-0 space-y-5">
            {data.my_attendance ? <MyAttendance meeting={data} /> : null}
            {showList ? <MeetingAttendance meeting={data} /> : null}
          </div>
        ) : null}
        {record ? (
          <div className="min-w-0 space-y-5">
            <MeetingMinutes meeting={data} />
          </div>
        ) : null}
      </div>
    </PageShell>
  );
}

function MeetingSummary({ meeting, onEdit }: { meeting: MeetingDetail; onEdit: () => void }) {
  const t = useTranslations("Meetings");
  const tErrors = useTranslations("Errors");
  const tShell = useTranslations("Shell");
  const when = useWhen();
  const queryClient = useQueryClient();
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const cancel = useMutation({
    mutationFn: () => cancelMeeting(meeting.id, reason.trim()),
    onSuccess: async (saved) => {
      queryClient.setQueryData(meetingKeys.detail(meeting.id), saved);
      setCancelling(false);
      await refreshMeetings(queryClient);
    },
  });
  const counts = meeting.counts;
  const joinUrl = safeWebUrl(meeting.meeting_link);

  return (
    <>
      <PageHeader eyebrow={tShell("groups.execution")} title={<bdi>{meeting.title}</bdi>}>
        {meeting.permissions.edit ? (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={onEdit}>
              <Pencil className="size-4" aria-hidden="true" />
              {t("edit")}
            </Button>
            {!cancelling ? (
              <Button variant="secondary" onClick={() => setCancelling(true)}>
                <Ban className="size-4" aria-hidden="true" />
                {t("cancelMeeting")}
              </Button>
            ) : null}
          </div>
        ) : null}
      </PageHeader>
      {cancel.isError ? <Alert tone="error">{errorText(cancel.error, tErrors)}</Alert> : null}
      {cancelling ? (
        <Card>
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              cancel.mutate();
            }}
          >
            <TextArea
              label={t("cancelReason")}
              rows={2}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="sm" loading={cancel.isPending}>
                {t("cancelConfirm")}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => setCancelling(false)}>
                {t("back")}
              </Button>
            </div>
          </form>
        </Card>
      ) : null}
      {meeting.status === "cancelled" ? (
        <Alert tone="warning">
          {meeting.cancel_reason ? t("cancelledBecause", { reason: meeting.cancel_reason }) : t("cancelledNotice")}
        </Alert>
      ) : null}
      <section className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
        <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4 border-b border-line p-4 sm:px-5">
          <div className="flex min-w-0 items-center gap-4">
            <DateTile date={meeting.starts_at} tone="solid" />
            <div className="min-w-0 space-y-2">
              <p className="flex items-center gap-1.5 font-semibold text-ink">
                <Clock className="size-4 shrink-0 text-muted" aria-hidden="true" />
                <span className="sr-only">{t("whenLabel")} : </span>
                {when(meeting.starts_at, meeting.ends_at)}
              </p>
              <MeetingBadges meeting={meeting} />
            </div>
          </div>
          {meeting.status !== "cancelled" ? (
            <div className="flex flex-wrap gap-2">
              {joinUrl ? (
                <a href={joinUrl} target="_blank" rel="noopener noreferrer" className={buttonClassName("primary")}>
                  <Video className="size-4" aria-hidden="true" />
                  {t("joinMeeting")}
                </a>
              ) : null}
              <a
                href={googleCalendarUrl(meeting)}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClassName("secondary")}
              >
                <CalendarPlus className="size-4" aria-hidden="true" />
                {t("addToGoogleCalendar")}
              </a>
            </div>
          ) : null}
        </div>
        <dl className="grid gap-x-6 gap-y-4 p-4 sm:grid-cols-2 sm:px-5 lg:grid-cols-4">
          <Fact label={t("locationLabel")}>
            <bdi>{meeting.location || t("noLocation")}</bdi>
          </Fact>
          <Fact label={t("unitLabel")}>
            <bdi>
              {[meeting.org_unit?.name ?? t("wholeTeam"), ...meeting.invited_units.map((item) => item.name)].join(", ")}
            </bdi>
          </Fact>
          <Fact label={t("organiserLabel")}>
            <bdi>
              {meeting.organiser.first_name} {meeting.organiser.last_name}
            </bdi>
          </Fact>
          <Fact label={t("countsLabel")}>
            {t("countsText", {
              invited: String(counts.invited),
              present: String(counts.present),
              late: String(counts.late),
              absent: String(counts.absent),
              excused: String(counts.excused),
            })}
          </Fact>
        </dl>
        {meeting.agenda ? (
          <div className="space-y-1.5 border-t border-line p-4 sm:px-5">
            <h2 className="text-xs text-muted">{t("agendaLabel")}</h2>
            <p dir="auto" className="max-w-4xl text-sm leading-relaxed whitespace-pre-line text-ink rtl:text-right">
              {meeting.agenda}
            </p>
          </div>
        ) : null}
      </section>
    </>
  );
}

/** « Je suis là », the viewer's attendance, and asking for an excuse (the Team Manager decides). */
function MyAttendance({ meeting }: { meeting: MeetingDetail }) {
  const t = useTranslations("Meetings");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const queryClient = useQueryClient();
  const mine = meeting.my_attendance!;
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState<ExcuseReason>("exam");
  const [note, setNote] = useState("");
  const onSaved = async (saved: MeetingDetail) => {
    queryClient.setQueryData(meetingKeys.detail(meeting.id), saved);
    setAsking(false);
    await refreshMeetings(queryClient);
  };
  const present = useMutation({ mutationFn: () => checkIn(meeting.id), onSuccess: onSaved });
  const excuse = useMutation({ mutationFn: () => askExcuse(meeting.id, reason, note.trim()), onSuccess: onSaved });
  const error = present.error ?? excuse.error;

  function submit(event: FormEvent) {
    event.preventDefault();
    excuse.mutate();
  }

  return (
    <Card title={t("myAttendanceTitle")}>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <AttendanceBadge status={mine.status} excuse={mine.excuse_status} />
          {mine.checked_in_at ? (
            <span className="text-sm text-muted">
              {t("checkedInAt", {
                time: format.dateTime(new Date(mine.checked_in_at), {
                  hour: "2-digit",
                  minute: "2-digit",
                  numberingSystem: "latn",
                }),
              })}
            </span>
          ) : null}
        </div>
        {error ? <Alert tone="error">{errorText(error, tErrors)}</Alert> : null}
        {meeting.permissions.check_in || (meeting.permissions.ask_excuse && !asking) ? (
          <div className="flex flex-wrap items-center gap-2">
            {meeting.permissions.check_in ? (
              <Button onClick={() => present.mutate()} loading={present.isPending}>
                <Hand className="size-4" aria-hidden="true" />
                {t("checkIn")}
              </Button>
            ) : null}
            {meeting.permissions.ask_excuse && !asking ? (
              <Button variant="secondary" onClick={() => setAsking(true)}>
                {mine.excuse_status === "requested" ? t("changeExcuse") : t("askExcuse")}
              </Button>
            ) : null}
          </div>
        ) : null}
        {meeting.permissions.check_in ? <p className="text-xs text-muted">{t("checkInHint")}</p> : null}
        {asking ? (
          <form onSubmit={submit} className="space-y-4 rounded-md border border-line bg-canvas p-4">
            <h3 className="text-sm font-semibold text-ink">{t("askExcuse")}</h3>
            <SelectField
              label={t("reasonLabel")}
              value={reason}
              onChange={(event) => setReason(event.target.value as ExcuseReason)}
            >
              {EXCUSE_REASONS.map((value) => (
                <option key={value} value={value}>
                  {t(`reason.${value}`)}
                </option>
              ))}
            </SelectField>
            <TextArea
              label={t("noteLabel")}
              hint={t("excuseHint")}
              rows={2}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="sm" loading={excuse.isPending}>
                {t("sendExcuse")}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => setAsking(false)}>
                {t("back")}
              </Button>
            </div>
          </form>
        ) : null}
      </div>
    </Card>
  );
}
