import type { ReactNode } from "react";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

const tones = {
  neutral: { bar: "", value: "text-navy" },
  danger: { bar: "bg-racing", value: "text-racing" },
  warning: { bar: "bg-amber", value: "text-navy" },
  success: { bar: "bg-green", value: "text-navy" },
};

export type Stat = {
  key: string;
  label: string;
  value: ReactNode;
  /** A line under the figure ("over the next 7 days"). */
  hint?: ReactNode;
  icon?: ReactNode;
  /** Only when it says something: red for late or blocked, amber for what to look at, green for fine. */
  tone?: keyof typeof tones;
  /** Makes the whole figure a link. */
  href?: string;
};

/** Figures that go together, side by side in one card, as on a pit wall. Two per line on a phone. */
export function StatStrip({ label, stats, className }: { label: string; stats: Stat[]; className?: string }) {
  return (
    <ul
      aria-label={label}
      className={cn(
        "flex flex-wrap gap-px overflow-hidden rounded-lg border border-line bg-line shadow-card",
        className,
      )}
    >
      {stats.map(({ key, label: name, value, hint, icon, tone = "neutral", href }) => {
        const body = (
          <>
            {tone === "neutral" ? null : (
              <span className={cn("absolute inset-x-0 top-0 h-[3px]", tones[tone].bar)} aria-hidden="true" />
            )}
            <span className="flex min-h-5 items-start justify-between gap-2">
              <span className="eyebrow">{name}</span>
              {icon ? (
                <span className="hidden shrink-0 text-subtle xl:block [&>svg]:size-5" aria-hidden="true">
                  {icon}
                </span>
              ) : null}
            </span>
            <span
              className={cn(
                "mt-1.5 block font-display text-3xl leading-none font-bold tabular-nums",
                tones[tone].value,
              )}
            >
              {value}
            </span>
            {hint ? <span className="mt-1.5 block text-xs text-muted">{hint}</span> : null}
          </>
        );
        const classes = "relative block h-full px-4 py-3.5 sm:px-5";
        return (
          <li key={key} className="min-w-0 flex-1 basis-36 bg-surface">
            {href ? (
              <Link
                href={href}
                className={cn(classes, "transition-colors hover:bg-canvas focus-visible:-outline-offset-2")}
              >
                {body}
              </Link>
            ) : (
              <div className={classes}>{body}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
