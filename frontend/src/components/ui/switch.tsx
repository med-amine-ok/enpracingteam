import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** An on/off choice: a native checkbox (keyboard, screen readers) drawn as a switch. Its label is written beside
 * it, in the same <label>. On: full, the knob at the end; off: empty, so that colour is not the only sign. */
export function Switch({ className, ...props }: Omit<ComponentProps<"input">, "type">) {
  return (
    <input
      type="checkbox"
      className={cn(
        "relative h-6 w-11 shrink-0 cursor-pointer appearance-none rounded-full border-2 border-muted bg-surface transition-colors",
        "before:absolute before:start-0.5 before:top-0.5 before:size-4 before:rounded-full before:bg-muted before:transition-transform",
        "checked:border-navy checked:bg-navy checked:before:translate-x-5 checked:before:bg-white rtl:checked:before:-translate-x-5",
        "disabled:cursor-not-allowed disabled:opacity-60",
        className,
      )}
      {...props}
    />
  );
}
