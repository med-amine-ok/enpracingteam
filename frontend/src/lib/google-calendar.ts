/** A link that opens Google Calendar on a new event, filled in (no Google sign-in or API key here: the member
 * adds it to their own calendar, which then reminds them). */
export function googleCalendarAllDayUrl({
  title,
  day,
  details = "",
}: {
  title: string;
  /** The day, as "YYYY-MM-DD". */
  day: string;
  details?: string;
}) {
  const start = day.replaceAll("-", "");
  const next = new Date(`${day}T00:00:00Z`);
  next.setUTCDate(next.getUTCDate() + 1);
  const end = next.toISOString().slice(0, 10).replaceAll("-", "");
  const params = new URLSearchParams({ action: "TEMPLATE", text: title, dates: `${start}/${end}`, details });
  return `https://calendar.google.com/calendar/render?${params.toString()}`;
}
