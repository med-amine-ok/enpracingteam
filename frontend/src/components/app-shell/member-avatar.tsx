import type { CSSProperties } from "react";
import type { Me } from "@/features/auth/api";
import { initials } from "@/lib/initials";
import { cn } from "@/lib/utils";

/** The member's initials, ringed in the colour of their department once it is known. */
export function MemberAvatar({ member, color, onDark }: { member: Me; color?: string; onDark?: boolean }) {
  return (
    <span
      className={cn(
        "grid size-8 shrink-0 place-items-center rounded-full bg-racing text-xs font-bold text-white",
        color && "ring-2 ring-offset-2",
        onDark ? "ring-offset-navy" : "ring-offset-surface",
      )}
      style={color ? ({ "--tw-ring-color": color } as CSSProperties) : undefined}
      title={`${member.first_name} ${member.last_name}`}
      aria-hidden="true"
    >
      {initials(member.first_name, member.last_name)}
    </span>
  );
}
