"use client";

import { useFormatter } from "next-intl";
import { cn } from "@/lib/utils";

/**
 * The day over its short month, to run the eye down a list of deadlines. "late" writes it in red: say so in words
 * too. "solid": on night blue, for the one date a card is about. The whole date is read out and shown on hover.
 */
export function DateTile({ date, tone = "plain" }: { date: string | null; tone?: "plain" | "late" | "solid" }) {
  const format = useFormatter();
  const solid = tone === "solid";
  const classes = cn(
    "flex shrink-0 flex-col items-center justify-center text-center font-display font-bold tabular-nums",
    solid ? "min-h-15 w-15 rounded-md border-t-4 border-racing bg-navy pb-1 text-white" : "w-11",
    tone === "late" ? "text-racing" : !solid && "text-navy",
  );
  if (!date) {
    return (
      <span className={cn(classes, "text-subtle")} aria-hidden="true">
        —
      </span>
    );
  }
  const value = new Date(date);
  const whole = format.dateTime(value, { dateStyle: "long", numberingSystem: "latn" });
  return (
    <time dateTime={date} title={whole} className={classes}>
      <span className="sr-only">{whole}</span>
      <span className={cn("leading-none", solid ? "text-[1.65rem]" : "text-xl")} aria-hidden="true">
        {format.dateTime(value, { day: "2-digit", numberingSystem: "latn" })}
      </span>
      <span
        className={cn("mt-0.5 font-sans text-2xs font-semibold uppercase", tone === "plain" && "text-muted")}
        aria-hidden="true"
      >
        {format.dateTime(value, { month: "short", numberingSystem: "latn" })}
      </span>
    </time>
  );
}
