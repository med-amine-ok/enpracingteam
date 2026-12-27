import { ArrowRight } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "@/i18n/navigation";

/** "See them all", at the end of a card's title. */
export function MoreLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex items-center gap-1.5 text-sm font-semibold text-muted transition-colors hover:text-racing"
    >
      {children}
      <ArrowRight className="size-3.5 shrink-0 rtl:rotate-180" aria-hidden="true" />
    </Link>
  );
}
