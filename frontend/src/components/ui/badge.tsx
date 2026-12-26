import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const tones = {
  neutral: "bg-[#eef1f4] text-[#46535f]",
  info: "bg-info-soft text-navy",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-racing-soft text-racing-strong",
  strong: "bg-navy text-white",
};

export type BadgeTone = keyof typeof tones;

/** A state or a tag. Its dot repeats the tone; an icon or a bare number goes without it. */
export function Badge({
  tone = "neutral",
  className,
  children,
}: {
  tone?: BadgeTone;
  className?: string;
  children: ReactNode;
}) {
  const dot = typeof children !== "number";
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded px-2 py-0.5 text-xs leading-5 font-semibold whitespace-nowrap",
        dot && "before:size-1.5 before:rounded-full before:bg-current has-[svg]:before:hidden",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
