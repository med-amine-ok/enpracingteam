"use client";

import { CalendarDays, CalendarPlus, ChevronRight, Clock, MapPin, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { LinesPlaceholder } from "@/components/ui/card";
import { DateTile } from "@/components/ui/date-tile";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import type { Meeting } from "./api";
import { AttendanceBadge, MeetingBadges, useWhen } from "./meeting-parts";
import { useMeetingRights, useMeetings } from "./queries";

/** The sessions of the viewer (all of them for the bureau): the coming ones, or the past ones. */
export function MeetingsPage() {
  const t = useTranslations("Meetings");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const [when, setWhen] = useState<"upcoming" | "past">("upcoming");
  const meetings = useMeetings(when);
  const rights = useMeetingRights();

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.execution")} title={t("title")} description={t("intro")}>
        <div className="flex flex-wrap items-center gap-2">
          {rights.data?.decide_excuses ? (
            <Link href="/meetings/excuses" className={buttonClassName("secondary")}>
              {t("excusesLink")}
              {rights.data.pending_excuses > 0 ? <Badge tone="danger">{rights.data.pending_excuses}</Badge> : null}
            </Link>
          ) : null}
          {rights.data?.schedule ? (
            <Link href="/meetings/new" className={buttonClassName("primary")}>
              <CalendarPlus className="size-4" aria-hidden="true" />
              {t("schedule")}
            </Link>
          ) : null}
        </div>
      </PageHeader>
      <Segmented
        label={t("scopeLabel")}
        value={when}
        onChange={setWhen}
        options={[
          { value: "upcoming", label: t("upcoming") },
          { value: "past", label: t("past") },
        ]}
        className="h-11"
      />
      {meetings.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(meetings.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => meetings.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !meetings.data ? (
        <LinesPlaceholder lines={4} />
      ) : meetings.data.length === 0 ? (
        <EmptyState icon={<CalendarDays />} title={when === "upcoming" ? t("emptyUpcoming") : t("emptyPast")} />
      ) : (
        <ul className="space-y-3">
          {meetings.data.map((meeting) => (
            <MeetingRow key={meeting.id} meeting={meeting} />
          ))}
        </ul>
      )}
    </PageShell>
  );
}

/** A session: its day, what it is, when, where and who for, then the viewer's attendance. The whole card opens it. */
function MeetingRow({ meeting }: { meeting: Meeting }) {
  const t = useTranslations("Meetings");
  const when = useWhen();
  const mine = meeting.my_attendance;
  const cancelled = meeting.status === "cancelled";
  // "Not checked in yet" says nothing of a session that will not take place.
  const showMine = mine && !(cancelled && mine.status === "pending" && mine.excuse_status === "none");
  return (
    <li>
      <Link
        href={`/meetings/${meeting.id}`}
        className="group flex items-center gap-4 rounded-lg border border-line bg-surface p-4 shadow-card transition-shadow hover:shadow-card-hover sm:px-5"
      >
        <span className={cn("self-start sm:self-center", cancelled && "opacity-50 grayscale")}>
          <DateTile date={meeting.starts_at} tone="solid" />
        </span>
        <span className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <span className="min-w-0 flex-1 basis-60 space-y-2">
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
              <bdi
                className={cn(
                  "heading text-xl leading-tight font-bold tracking-wide break-words",
                  cancelled ? "text-muted" : "text-navy",
                )}
              >
                {meeting.title}
              </bdi>
              <MeetingBadges meeting={meeting} />
            </span>
            <span className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-sm text-muted">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="size-4 shrink-0" aria-hidden="true" />
                {when(meeting.starts_at, meeting.ends_at)}
              </span>
              {meeting.location ? (
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="size-4 shrink-0" aria-hidden="true" />
                  <bdi>{meeting.location}</bdi>
                </span>
              ) : null}
              <span className="inline-flex items-center gap-1.5">
                <Users className="size-4 shrink-0" aria-hidden="true" />
                <bdi>{meeting.org_unit?.name ?? t("wholeTeam")}</bdi>
              </span>
            </span>
          </span>
          {showMine ? <AttendanceBadge status={mine.status} excuse={mine.excuse_status} /> : null}
        </span>
        <ChevronRight
          className="size-4 shrink-0 text-subtle transition-colors group-hover:text-racing max-sm:hidden rtl:rotate-180"
          aria-hidden="true"
        />
      </Link>
    </li>
  );
}
