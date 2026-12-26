"use client";

import { useId, type ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** A text of several lines, styled like the text fields. */
export function TextArea({
  label,
  hint,
  hideLabel,
  id,
  className,
  rows = 3,
  ...props
}: ComponentProps<"textarea"> & {
  label: string;
  /** What to write, under the field. */
  hint?: string;
  /** Its card already has the same title: the label is then for screen readers only. */
  hideLabel?: boolean;
}) {
  const generatedId = useId();
  const textId = id ?? generatedId;
  return (
    <div className="space-y-1.5">
      <label htmlFor={textId} className={hideLabel ? "sr-only" : "block text-sm font-semibold text-ink"}>
        {label}
      </label>
      <textarea
        id={textId}
        rows={rows}
        aria-describedby={hint ? `${textId}-hint` : undefined}
        className={cn(
          "w-full rounded-md border border-line bg-surface px-3 py-2.5 text-sm text-ink shadow-xs transition",
          "placeholder:text-muted/70 focus:border-navy focus:ring-3 focus:ring-navy/10 focus:outline-none",
          "disabled:opacity-60 aria-invalid:border-racing",
          className,
        )}
        {...props}
      />
      {hint ? (
        <p id={`${textId}-hint`} className="text-xs text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
