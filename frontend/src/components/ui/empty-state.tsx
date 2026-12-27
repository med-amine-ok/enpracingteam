import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** In place of a list with nothing in it: why, and what to do next when there is something to do. */
export function EmptyState({
  icon,
  title,
  text,
  action,
  className,
}: {
  icon?: ReactNode;
  title: ReactNode;
  text?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "grid place-items-center gap-3 rounded-lg border border-dashed border-line bg-surface/60 px-6 py-12 text-center",
        className,
      )}
    >
      {icon ? (
        <span className="text-subtle [&>svg]:size-8" aria-hidden="true">
          {icon}
        </span>
      ) : null}
      <p className="font-medium text-ink">{title}</p>
      {text ? <p className="max-w-md text-sm text-muted">{text}</p> : null}
      {action}
    </div>
  );
}
