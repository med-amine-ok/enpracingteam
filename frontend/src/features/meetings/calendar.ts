import { safeWebUrl } from "@/lib/links";

/** "2026-12-13T09:00:00Z" → "20261213T090000Z", the date format of Google Calendar links (UTC). */
export function calendarStamp(iso: string) {
  return new Date(iso).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

type CalendarSession = {
  title: string;
  starts_at: string;
  ends_at: string;
  location?: string | null;
  meeting_link?: string | null;
  agenda?: string | null;
};

/** A link that opens Google Calendar with the session filled in, ready to add (no account access needed). */
export function googleCalendarUrl(session: CalendarSession) {
  const link = safeWebUrl(session.meeting_link);
  const details = [session.agenda?.trim(), link].filter(Boolean).join("\n\n");
  const params = new URLSearchParams({
    action: "TEMPLATE",
    text: session.title,
    dates: `${calendarStamp(session.starts_at)}/${calendarStamp(session.ends_at)}`,
  });
  if (details) {
    params.set("details", details);
  }
  const location = session.location?.trim() || link;
  if (location) {
    params.set("location", location);
  }
  return `https://calendar.google.com/calendar/render?${params.toString()}`;
}
