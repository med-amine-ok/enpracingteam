import type { ReactNode } from "react";
import { ProgressBar } from "@/components/ui/progress-bar";
import { cn } from "@/lib/utils";

/**
 * The top of the page of a Work Order and of a Deliverable: where it stands and how far it is, then its facts.
 * `states` and `children` are <Fact>s. A `progress` of null: nothing planned yet, said by `noProgress`.
 * `note` goes under the bar.
 */
export function SummaryCard({
  states,
  progress,
  progressLabel,
  noProgress,
  note,
  className,
  children,
}: {
  states: ReactNode;
  progress: number | null;
  progressLabel: string;
  noProgress?: string;
  note?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={cn("overflow-hidden rounded-lg border border-line bg-surface shadow-card", className)}>
      <div className="flex flex-wrap items-center justify-between gap-x-10 gap-y-4 border-b border-line px-4 py-4 sm:px-5">
        <dl className="flex flex-wrap gap-x-8 gap-y-3">{states}</dl>
        <div className="min-w-0 flex-1 basis-56 space-y-1.5 sm:max-w-sm">
          <div className="flex items-center gap-4">
            {progress === null ? (
              <span className="text-sm text-muted">{noProgress}</span>
            ) : (
              <>
                <ProgressBar value={progress} label={progressLabel} className="h-2.5 min-w-0 flex-1" />
                <span className="font-display text-2xl leading-none font-bold text-navy tabular-nums">
                  {Math.round(progress)} %
                </span>
              </>
            )}
          </div>
          {note}
        </div>
      </div>
      <dl className="grid gap-x-6 gap-y-4 px-4 py-4 sm:grid-cols-2 sm:px-5 lg:grid-cols-4">{children}</dl>
    </section>
  );
}

/** A small label and its value, in a <dl>. */
export function Fact({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  return (
    <div className={cn("min-w-0 space-y-1", className)}>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="text-sm font-medium break-words text-ink">{children}</dd>
    </div>
  );
}
