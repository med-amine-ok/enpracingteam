import type { ReactNode } from "react";

/** Title of a page behind the two racing stripes, with its introduction and optional actions at the end. */
export function PageHeader({
  title,
  description,
  eyebrow,
  children,
}: {
  title: ReactNode;
  description?: string;
  /** A short label above the title ("Logistique", "Équipe"). */
  eyebrow?: string;
  children?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="relative min-w-0 flex-1 basis-72 space-y-1.5 ps-5">
        <span className="absolute inset-y-0.5 start-1 flex -skew-x-6 gap-[3px] rtl:skew-x-6" aria-hidden="true">
          <span className="w-[3px] bg-racing" />
          <span className="w-[3px] bg-navy" />
        </span>
        {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
        <h1 className="heading text-3xl leading-none font-extrabold tracking-wide text-navy sm:text-[2.5rem]">
          {title}
        </h1>
        {description ? <p className="max-w-3xl text-sm text-muted sm:text-base">{description}</p> : null}
      </div>
      {children}
    </header>
  );
}
