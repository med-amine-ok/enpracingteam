import { cn } from "@/lib/utils";

/** The charter's scale: a first warning, a second one with a council, a third one that prepares an exclusion. */
const LEVELS = ["bg-amber/60", "bg-amber", "bg-racing"] as const;

/** The step of a warning among the three of the season. Decorative: its number is always written beside it. */
export function WarningMarks({ level, cancelled = false }: { level: number; cancelled?: boolean }) {
  const fill = cancelled ? "bg-subtle" : LEVELS[Math.min(Math.max(level, 1), LEVELS.length) - 1];
  return (
    <span className="flex shrink-0" aria-hidden="true">
      {LEVELS.map((_, index) => (
        <span
          key={index}
          className={cn(
            "-ms-1 h-8 w-4.5 [clip-path:polygon(40%_0,100%_0,60%_100%,0_100%)] first:ms-0",
            index < level ? fill : "bg-line",
          )}
        />
      ))}
    </span>
  );
}
