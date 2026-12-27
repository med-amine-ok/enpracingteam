"use client";

import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type SegmentedProps<T extends string> = {
  label: string;
  value: T;
  /** `count`: how many things are behind the choice; `attention`: they await the viewer. */
  options: { value: T; label: string; icon?: ReactNode; count?: number; attention?: boolean }[];
  onChange: (value: T) => void;
  /** The choices are different views of the page, said as tabs to screen readers. */
  tabs?: boolean;
  className?: string;
};

/** A few mutually exclusive choices shown side by side ("All" / "Mine"). Never wider than its place: on a phone,
 * the choices that do not fit are reached by sliding them sideways. */
export function Segmented<T extends string>({ label, value, options, onChange, tabs, className }: SegmentedProps<T>) {
  return (
    <div
      role={tabs ? "tablist" : "group"}
      aria-label={label}
      className={cn(
        "inline-flex max-w-full [scrollbar-width:none] overflow-x-auto rounded-md border border-line bg-surface p-0.5 shadow-xs",
        className,
      )}
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          {...(tabs
            ? { role: "tab", "aria-selected": option.value === value }
            : { "aria-pressed": option.value === value })}
          onClick={() => onChange(option.value)}
          className={cn(
            "inline-flex shrink-0 items-center gap-2 rounded px-3 py-1.5 text-sm font-semibold whitespace-nowrap transition-colors",
            option.value === value ? "bg-navy text-white" : "text-muted hover:text-ink",
          )}
        >
          {option.icon ? (
            <span className="[&>svg]:size-4" aria-hidden="true">
              {option.icon}
            </span>
          ) : null}
          {option.label}
          {option.count !== undefined ? (
            <span
              className={cn(
                "min-w-5 rounded-full px-1.5 text-center text-xs leading-5 font-bold tabular-nums",
                option.value === value
                  ? "bg-white/20"
                  : option.attention
                    ? "bg-warning-soft text-warning"
                    : "bg-canvas text-ink",
              )}
            >
              {String(option.count)}
            </span>
          ) : null}
        </button>
      ))}
    </div>
  );
}
