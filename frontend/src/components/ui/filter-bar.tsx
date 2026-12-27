"use client";

import { SlidersHorizontal } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { buttonClassName } from "./button";

type FilterBarProps = {
  /** The word on the button that opens the filters on a phone. */
  label: string;
  /** The search box: always in view. */
  search?: ReactNode;
  /** How many filters are on, written on that button. */
  active?: number;
  className?: string;
  /** The filters: SelectField, Segmented… */
  children: ReactNode;
};

/** The search and the filters of a list, on one line. On a phone, a button opens the filters. */
export function FilterBar({ label, search, active = 0, className, children }: FilterBarProps) {
  const id = useId();
  const [open, setOpen] = useState(false);
  return (
    <div className={cn("flex flex-wrap items-end gap-3", className)}>
      {search ? <div className="min-w-0 flex-1 basis-48">{search}</div> : null}
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((value) => !value)}
        className={cn(buttonClassName("secondary"), "md:hidden")}
      >
        <SlidersHorizontal className="size-4" aria-hidden="true" />
        {active > 0 ? `${label} (${active})` : label}
      </button>
      <div
        id={id}
        className={cn("flex flex-wrap items-end gap-3 max-md:w-full max-md:*:w-full", !open && "max-md:hidden")}
      >
        {children}
      </div>
    </div>
  );
}
