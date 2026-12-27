import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** The frame of a page's content: one width for the whole ERP, so that nothing moves from one tab to the next. */
export function PageShell({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn("mx-auto w-full max-w-7xl space-y-5", className)}>{children}</div>;
}
