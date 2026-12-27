import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** The name of a unit after a slanted mark in its department's colour (`color` of its livery, lib/livery). The
 * name stays in the page's own colour: several liveries are too bright to be read as text. */
export function UnitMark({ color, className, children }: { color: string; className?: string; children: ReactNode }) {
  return (
    <span className={cn("inline-flex min-w-0 items-center gap-2", className)}>
      <span
        className="h-4 w-[5px] shrink-0 -skew-x-12 rtl:skew-x-12"
        style={{ background: color }}
        aria-hidden="true"
      />
      <bdi className="min-w-0 rtl:text-right">{children}</bdi>
    </span>
  );
}
