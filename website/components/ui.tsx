import Link from "next/link";
import type { ReactNode } from "react";
import { Reveal, SplitTitle } from "@/components/anim";

/** Inline icons | one consistent 24px stroke set (no glyph arrows). */
export function Icon({
  name,
  size = 18,
}: {
  name: "arrow" | "down" | "up-right" | "close" | "plus";
  size?: number;
}) {
  const d = {
    arrow: "M4 12h15M13 6l6 6-6 6",
    down: "M12 4v14M6 12l6 6 6-6M5 21h14",
    "up-right": "M7 17 17 7M8 7h9v9",
    close: "M6 6l12 12M18 6 6 18",
    plus: "M12 5v14M5 12h14",
  }[name];
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="square"
      aria-hidden
    >
      <path d={d} />
    </svg>
  );
}

type BtnProps = {
  href: string;
  children: string;
  variant?: "primary" | "ghost" | "paper";
  icon?: "arrow" | "down" | "up-right";
  size?: "sm" | "md" | "lg";
  download?: boolean;
  external?: boolean;
  className?: string;
};

/**
 * Notched "number-board" button: label + square cap holding the icon.
 * The label rolls to a duplicate on hover (data-label), the icon exits and re-enters.
 */
export function Btn({
  href,
  children,
  variant = "primary",
  icon = "arrow",
  size = "md",
  download,
  external,
  className = "",
}: BtnProps) {
  const cls = `btn btn-${variant} btn-${size} ${className}`;
  const inner = (
    <>
      <span className="btn-label" data-label={children}>
        <span>{children}</span>
      </span>
      <span className="btn-cap">
        <span className="btn-ico">
          <Icon name={icon} />
        </span>
        <span className="btn-ico btn-ico-2">
          <Icon name={icon} />
        </span>
      </span>
    </>
  );
  // pages of this site navigate in place; files and other sites use a plain link
  if (href.startsWith("/") && !download)
    return (
      <Link href={href} className={cls}>
        {inner}
      </Link>
    );
  return (
    <a
      href={href}
      className={cls}
      {...(download ? { download: true } : {})}
      {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
    >
      {inner}
    </a>
  );
}

/** Timing-screen style section header: code · name · ruler · meta, then title + description. */
export function SectionHead({
  code,
  name,
  meta,
  title,
  desc,
  as = "h2",
}: {
  code: string;
  name: string;
  meta?: string;
  title: ReactNode[];
  desc?: string;
  as?: "h1" | "h2";
}) {
  return (
    <header className="sec-head">
      <Reveal className="sec-bar" from="left">
        <span className="sec-code">{code}</span>
        <span className="sec-name">{name}</span>
        <span className="sec-ruler" aria-hidden />
        {meta && <span className="sec-meta">{meta}</span>}
      </Reveal>
      <div className="sec-body">
        <SplitTitle as={as} className="sec-title" lines={title} />
        {desc && (
          <Reveal as="p" className="sec-desc" delay={0.15}>
            {desc}
          </Reveal>
        )}
      </div>
    </header>
  );
}
