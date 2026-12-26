import { cn } from "@/lib/utils";

/**
 * The steps of something, one slanted light each: green when done, blue for the one under way, amber when it is
 * blocked. `label` says it in words, for screen readers ("2 of 7 steps done"); a page also writes it beside.
 */
export function StepTrack({
  done,
  total,
  current = "waiting",
  label,
  className,
}: {
  done: number;
  total: number;
  /** The step after the last one done. */
  current?: "waiting" | "active" | "blocked";
  label: string;
  className?: string;
}) {
  return (
    <span role="img" aria-label={label} className={cn("inline-flex w-full max-w-44 gap-[3px] px-0.5", className)}>
      {Array.from({ length: total }, (_, index) => (
        <span
          key={index}
          className={cn(
            "h-2 min-w-1 flex-1 -skew-x-[18deg] rtl:skew-x-[18deg]",
            index < done
              ? "bg-green"
              : index === done && current !== "waiting"
                ? current === "blocked"
                  ? "bg-amber"
                  : "bg-progress"
                : "bg-line",
          )}
        />
      ))}
    </span>
  );
}
