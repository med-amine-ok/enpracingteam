"use client";

import { AnimatePresence, motion, useMotionValueEvent, useScroll, useSpring } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { NAV } from "@/lib/content";
import { Btn } from "@/components/ui";

/** Fixed navigation, page progress and the wipe played between pages. */
export default function Chrome() {
  const pathname = usePathname();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const { scrollY, scrollYProgress } = useScroll();
  const progress = useSpring(scrollYProgress, { stiffness: 160, damping: 30 });

  useMotionValueEvent(scrollY, "change", (y) => setScrolled(y > 60));

  useEffect(() => {
    document.documentElement.classList.toggle("menu-open", open);
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      toggle.current?.focus();
    };
    // the full-screen menu only exists on narrow screens
    const wide = matchMedia("(min-width: 1101px)");
    const onWide = () => wide.matches && setOpen(false);
    addEventListener("keydown", onKey);
    wide.addEventListener("change", onWide);
    return () => {
      removeEventListener("keydown", onKey);
      wide.removeEventListener("change", onWide);
    };
  }, [open]);

  const close = () => setOpen(false);

  return (
    <>
      <AnimatePresence initial={false}>
        <motion.div
          key={pathname}
          className="page-wipe"
          initial={{ clipPath: "inset(0% 0% 0% 0%)" }}
          animate={{ clipPath: "inset(0% 0% 0% 100%)" }}
          transition={{ duration: 0.75, ease: [0.77, 0, 0.18, 1] }}
          aria-hidden
        />
      </AnimatePresence>
      <div className="lapbar" aria-hidden>
        <motion.div className="lapbar-fill" style={{ scaleX: progress }} />
      </div>
      <header className={`nav ${scrolled ? "nav-scrolled" : ""} ${open ? "nav-menu-open" : ""}`}>
        <div className="wrap nav-inner">
          <Link href="/" className="brand" aria-label="ENP Racing Team home" onClick={close}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/r-mark.png" alt="" className="brand-mark" />
            <span className="brand-text">ENP Racing Team</span>
          </Link>
          <nav id="main-nav" className={`nav-links ${open ? "open" : ""}`} aria-label="Main navigation">
            {NAV.map((n) => {
              const active = pathname === n.href;
              return (
                <Link
                  key={n.href}
                  href={n.href}
                  className={active ? "active" : ""}
                  aria-current={active ? "page" : undefined}
                  onClick={close}
                >
                  <span>{n.label}</span>
                  {active && <motion.i layoutId="nav-mark" className="nav-mark" aria-hidden />}
                </Link>
              );
            })}
            <span className="nav-cta" onClick={close}>
              {/* the deck bar is where visitors pick English or French */}
              <Btn href="/partners#deck" icon="down" size="sm">
                Sponsorship deck
              </Btn>
            </span>
          </nav>
          <button
            ref={toggle}
            className={`nav-toggle ${open ? "open" : ""}`}
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            aria-controls="main-nav"
            onClick={() => setOpen(!open)}
          >
            <i />
            <i />
          </button>
        </div>
      </header>
    </>
  );
}
