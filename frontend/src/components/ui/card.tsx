import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type CardProps = {
  title?: string;
  description?: string;
  /** Shown at the end of the title line (a button, a count…). */
  action?: ReactNode;
  /** Beside the title (how many are late…). */
  badge?: ReactNode;
  /** A list that runs from edge to edge: a line under the title, and no padding around the content. */
  flush?: boolean;
  className?: string;
  children: ReactNode;
};

export function Card({ title, description, action, badge, flush, className, children }: CardProps) {
  return (
    <section
      className={cn(
        "rounded-lg border border-line bg-surface shadow-card",
        flush ? "overflow-hidden" : "p-4 sm:p-5",
        className,
      )}
    >
      {title ? (
        <header className={cn(flush ? "border-b border-line px-4 py-2.5 sm:px-5" : "mb-4")}>
          {/* A long button goes under a short title, rather than being folded beside it. */}
          <div className={cn("flex flex-wrap items-center justify-between gap-x-3 gap-y-2", flush && "min-h-7")}>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h2 className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
                <span className="heading-mark" aria-hidden="true" />
                {title}
              </h2>
              {badge}
            </div>
            {action}
          </div>
          {description ? <p className="mt-1 text-sm text-muted">{description}</p> : null}
        </header>
      ) : null}
      {children}
    </section>
  );
}

/** Grey bars standing for text while the API has not answered. */
export function LinesPlaceholder({ lines }: { lines: number }) {
  return (
    <div className="space-y-3" aria-hidden="true">
      {Array.from({ length: lines }, (_, index) => (
        <div key={index} className="h-4 animate-pulse rounded bg-line" style={{ width: `${85 - index * 15}%` }} />
      ))}
    </div>
  );
}
