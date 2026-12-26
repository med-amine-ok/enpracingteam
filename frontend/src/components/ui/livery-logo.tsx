import Image from "next/image";
import type { Livery } from "@/lib/livery";
import { cn } from "@/lib/utils";

/** The logo of a department's Formula 1 team, ringed in its colour. On a dark area; the unit is written beside it. */
export function LiveryLogo({ livery, className }: { livery: Pick<Livery, "color" | "logo">; className?: string }) {
  return (
    <span
      className={cn("grid size-9 shrink-0 place-items-center rounded-full border-2 bg-black/45", className)}
      style={{ borderColor: livery.color }}
      aria-hidden="true"
    >
      <Image src={livery.logo} alt="" width={48} height={48} className="size-6 object-contain" />
    </span>
  );
}
