"use client";

import { CalendarX2, ChevronLeft, ChevronRight } from "lucide-react";
import { useFormatter, useTranslations, type DateTimeFormatOptions } from "next-intl";
import { useSearchParams } from "next/navigation";
import type { CSSProperties } from "react";
import { Alert } from "@/components/ui/alert";
import { buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { Link, useRouter } from "@/i18n/navigation";
import { clubDateTime, clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import type { Reservation } from "./api";
import { useEquipmentList, useWeekReservations } from "./queries";
import { WorkshopTabs, personName } from "./workshop-parts";

const FIRST_HOUR = 7;
const LAST_HOUR = 23;
const HOUR_HEIGHT = 40; // pixels
// The hours always drawn; the earlier and later ones only in a week that uses them.
const USUAL_HOURS = [8, 18];
// The equipment's colours on the calendar, by their place in the week's list (names of globals.css). Not red, which
// means late or blocked.
const COLOURS = [
  "var(--color-navy)",
  "var(--color-info)",
  "var(--color-green)",
  "var(--color-amber)",
  "var(--color-subtle)",
];

/** "2026-10-19" plus `days`. */
function addDays(day: string, days: number) {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** The Monday of a day's week. */
function mondayOf(day: string) {
  const weekday = (new Date(`${day}T12:00:00Z`).getUTCDay() + 6) % 7; // Monday 0 … Sunday 6
  return addDays(day, -weekday);
}

/** A moment of the API in the club's time: its day ("YYYY-MM-DD") and its minutes since midnight. */
function clubMoment(value: string) {
  const text = clubDateTime(new Date(value)); // "YYYY-MM-DDTHH:mm"
  return { day: text.slice(0, 10), minutes: Number(text.slice(11, 13)) * 60 + Number(text.slice(14, 16)) };
}

type Segment = { reservation: Reservation; top: number; height: number };

/** The part of each slot shown on a day, between FIRST_HOUR and LAST_HOUR (a slot over midnight on two days). */
function segmentsOf(reservations: Reservation[], day: string): Segment[] {
  const segments: Segment[] = [];
  for (const reservation of reservations) {
    const from = clubMoment(reservation.reserved_from);
    const to = clubMoment(reservation.reserved_to);
    if (from.day > day || to.day < day || (to.day === day && to.minutes === 0)) {
      continue;
    }
    const start = Math.max(from.day === day ? from.minutes : 0, FIRST_HOUR * 60);
    const end = Math.min(to.day === day ? to.minutes : 24 * 60, LAST_HOUR * 60);
    if (end <= start) {
      continue; // all of it before FIRST_HOUR or after LAST_HOUR: nothing to draw that day
    }
    const top = ((Math.min(start, LAST_HOUR * 60 - 30) - FIRST_HOUR * 60) / 60) * HOUR_HEIGHT;
    segments.push({ reservation, top, height: Math.max(((end - start) / 60) * HOUR_HEIGHT, 20) });
  }
  return segments;
}

/** The slots of a day that are at the same hours, side by side: the place of each one and how many share the width. */
export function sideBySide(segments: { top: number; height: number }[]) {
  const places = segments.map(() => ({ lane: 0, lanes: 1 }));
  const order = segments.map((_, index) => index).sort((a, b) => segments[a].top - segments[b].top);
  let group: number[] = [];
  let ends: number[] = []; // where the last slot of each lane of the group ends
  const close = () => {
    for (const index of group) {
      places[index].lanes = ends.length;
    }
    group = [];
    ends = [];
  };
  for (const index of order) {
    const { top, height } = segments[index];
    if (ends.every((end) => end <= top)) {
      close();
    }
    const free = ends.findIndex((end) => end <= top);
    const lane = free === -1 ? ends.length : free;
    ends[lane] = top + height;
    places[index].lane = lane;
    group.push(index);
  }
  close();
  return places;
}

/** The Figma's week calendar of the workshop: every equipment's slots, day by day (decision D-022). The week is in
 * the address (?week=2026-10-19, ?equipment=3): read inside Suspense. */
export function WeekCalendar() {
  const t = useTranslations("Workshop");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const router = useRouter();
  const params = useSearchParams();
  const asked = params.get("week") ?? "";
  const monday = mondayOf(/^\d{4}-\d{2}-\d{2}$/.test(asked) ? asked : clubToday(new Date()));
  const equipment = params.get("equipment") ?? "";
  const slots = useWeekReservations(monday, equipment ? Number(equipment) : undefined);
  const items = useEquipmentList();
  const days = Array.from({ length: 7 }, (_, index) => addDays(monday, index));
  const order = [...new Set((slots.data ?? []).map((slot) => slot.equipment.id))];
  const colourOf = (id: number) => COLOURS[order.indexOf(id) % COLOURS.length];
  const date = (day: string, options: DateTimeFormatOptions) =>
    format.dateTime(new Date(`${day}T12:00:00Z`), { ...options, numberingSystem: "latn" });
  const time = (value: string) =>
    format.dateTime(new Date(value), { hour: "2-digit", minute: "2-digit", hourCycle: "h23", numberingSystem: "latn" });
  const href = (week: string, item = equipment) => `/workshop/calendar?week=${week}${item ? `&equipment=${item}` : ""}`;
  const today = clubToday(new Date());
  const week = days.map((day) => ({ day, segments: segmentsOf(slots.data ?? [], day) }));
  const drawn = week.flatMap(({ segments }) => segments);
  const firstHour = Math.min(USUAL_HOURS[0], ...drawn.map(({ top }) => FIRST_HOUR + Math.floor(top / HOUR_HEIGHT)));
  const lastHour = Math.max(
    USUAL_HOURS[1],
    ...drawn.map(({ top, height }) => FIRST_HOUR + Math.ceil((top + height) / HOUR_HEIGHT)),
  );

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("calendarIntro")} />
      <WorkshopTabs current="calendar" />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="heading me-3 w-full text-xl font-bold tracking-wide text-navy sm:w-auto">
            {t("weekOf", {
              start: date(monday, { day: "numeric", month: "long" }),
              end: date(addDays(monday, 6), { day: "numeric", month: "long", year: "numeric" }),
            })}
          </h2>
          <Link href={href(addDays(monday, -7))} className={buttonClassName("secondary", "sm")}>
            <ChevronLeft className="size-4 rtl:rotate-180" aria-hidden="true" />
            {t("previousWeek")}
          </Link>
          <Link href={href(mondayOf(today))} className={buttonClassName("ghost", "sm")}>
            {t("thisWeek")}
          </Link>
          <Link href={href(addDays(monday, 7))} className={buttonClassName("secondary", "sm")}>
            {t("nextWeek")}
            <ChevronRight className="size-4 rtl:rotate-180" aria-hidden="true" />
          </Link>
        </div>
        <div className="w-full sm:w-64">
          <SelectField
            label={t("calendarEquipment")}
            value={equipment}
            onChange={(event) => router.replace(href(monday, event.target.value))}
          >
            <option value="">{t("allEquipment")}</option>
            {(items.data ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </SelectField>
        </div>
      </div>
      {slots.isError ? (
        <Alert tone="error">{errorText(slots.error, tErrors)}</Alert>
      ) : !slots.data ? (
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      ) : slots.data.length === 0 ? (
        <EmptyState icon={<CalendarX2 />} title={t("noSlots")} />
      ) : (
        <div className="@container">
          {/* Seven columns by the hour; in a narrow place (a phone), the days one under the other. */}
          <div className="grid overflow-hidden rounded-lg border border-line bg-surface shadow-card @3xl:grid-cols-[3rem_repeat(7,minmax(0,1fr))]">
            <div aria-hidden="true" className="hidden @3xl:block">
              <div className="h-10 border-b border-line bg-canvas" />
              <ol>
                {Array.from({ length: lastHour - firstHour }, (_, index) => (
                  <li
                    key={index}
                    className="border-b border-line pe-1.5 pt-0.5 text-end text-2xs text-muted tabular-nums last:border-b-0"
                    style={{ height: HOUR_HEIGHT }}
                  >
                    {String(firstHour + index).padStart(2, "0")}h
                  </li>
                ))}
              </ol>
            </div>
            {week.map(({ day, segments }) => {
              const places = sideBySide(segments);
              return (
                <div
                  key={day}
                  className="flex min-w-0 border-line not-last:border-b @3xl:block @3xl:border-s @3xl:not-last:border-b-0"
                >
                  <p
                    className={cn(
                      "max-@3xl:border-e flex w-16 shrink-0 items-start justify-center border-line bg-canvas px-2 py-3 text-center text-xs font-semibold @3xl:h-10 @3xl:w-auto @3xl:items-center @3xl:border-b @3xl:py-0",
                      day === today ? "text-navy" : "text-muted",
                    )}
                  >
                    <span className={cn(day === today && "rounded bg-navy px-2 py-0.5 text-white")}>
                      {date(day, { weekday: "short", day: "numeric" })}
                    </span>
                  </p>
                  <ul
                    aria-label={date(day, { weekday: "long", day: "numeric", month: "long" })}
                    className="min-w-0 flex-1 space-y-2 p-2 empty:p-3 empty:text-subtle empty:after:content-['—'] @3xl:relative @3xl:h-(--day) @3xl:space-y-0 @3xl:bg-(image:--hours) @3xl:p-0 @3xl:empty:p-0 @3xl:empty:after:content-none"
                    style={
                      {
                        "--day": `${(lastHour - firstHour) * HOUR_HEIGHT}px`,
                        "--hours": `repeating-linear-gradient(to bottom, transparent 0 ${HOUR_HEIGHT - 1}px, var(--color-line) ${HOUR_HEIGHT - 1}px ${HOUR_HEIGHT}px)`,
                      } as CSSProperties
                    }
                  >
                    {segments.map(({ reservation, top, height }, index) => (
                      <li
                        key={reservation.id}
                        title={`${reservation.equipment.name} · ${personName(reservation.reserved_by)}`}
                        className="overflow-hidden rounded border-s-[3px] px-3 py-2 text-sm text-ink @3xl:absolute @3xl:start-(--start) @3xl:top-(--top) @3xl:h-(--height) @3xl:w-(--width) @3xl:px-1.5 @3xl:py-0.5 @3xl:text-2xs @3xl:leading-tight @3xl:shadow-xs"
                        style={
                          {
                            "--top": `${top - (firstHour - FIRST_HOUR) * HOUR_HEIGHT}px`,
                            "--height": `${height - 1}px`,
                            "--start": `calc(${(places[index].lane / places[index].lanes) * 100}% + 2px)`,
                            "--width": `calc(${100 / places[index].lanes}% - 4px)`,
                            borderInlineStartColor: colourOf(reservation.equipment.id),
                            background: `color-mix(in srgb, ${colourOf(reservation.equipment.id)} 12%, white)`,
                          } as CSSProperties
                        }
                      >
                        <Link
                          href={`/workshop/${reservation.equipment.id}`}
                          dir="auto"
                          className="block font-semibold hover:underline @3xl:truncate rtl:text-right"
                        >
                          {reservation.equipment.name}
                        </Link>
                        <span className="block tabular-nums @3xl:truncate rtl:text-right" dir="ltr">
                          {time(reservation.reserved_from)}–{time(reservation.reserved_to)}
                        </span>
                        <span dir="auto" className="block truncate text-muted rtl:text-right">
                          {personName(reservation.reserved_by)}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </PageShell>
  );
}
