import { cn } from "@/lib/utils";

/**
 * How much of something is done, in ten segments: blue while the work goes on, green once it is all done.
 * Never red, which means late or blocked. Give its height and place with `className`; the number, when the page
 * writes it, stands beside the bar.
 */
export function ProgressBar({ value, label, className }: { value: number; label: string; className?: string }) {
  const percent = Math.min(100, Math.max(0, value));
  return (
    <span
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(percent)}
      className={cn("segments h-2 overflow-hidden rounded-xs bg-line", className)}
    >
      <span
        className={cn("block h-full transition-[width]", percent >= 100 ? "bg-green" : "bg-progress")}
        style={{ width: `${percent}%` }}
      />
    </span>
  );
}
