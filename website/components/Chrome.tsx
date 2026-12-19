"use client";

import { useEffect, useRef, useState } from "react";
import { NAV } from "@/lib/content";
import { Btn } from "@/components/ui";

/** Fixed navigation and page progress. */
export default function Chrome() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState("");
  const progRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(scrollY > 60);
      const h = document.documentElement.scrollHeight - innerHeight;
      if (progRef.current) progRef.current.style.transform = `scaleX(${h > 0 ? scrollY / h : 0})`;
    };
    onScroll();
    addEventListener("scroll", onScroll, { passive: true });

    const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && setActive(e.target.id)), {
      rootMargin: "-45% 0px -50% 0px",
    });
    NAV.forEach(({ id }) => {
      const el = document.getElementById(id);
      if (el) io.observe(el);
    });

    return () => {
      removeEventListener("scroll", onScroll);
      io.disconnect();
    };
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("menu-open", open);
  }, [open]);

  return (
    <>
      <div className="lapbar" aria-hidden>
        <div ref={progRef} className="lapbar-fill" />
      </div>
      <header
        className={`nav ${scrolled ? "nav-scrolled" : ""} ${open ? "nav-menu-open" : ""}`}
      >
        <div className="wrap nav-inner">
          <a href="#top" className="brand" aria-label="ENP Racing Team home">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/r-mark.png" alt="" className="brand-mark" />
            <span className="brand-text">
              ENP Racing Team
              <small>National Polytechnic School · Algiers</small>
            </span>
          </a>
          <nav className={`nav-links ${open ? "open" : ""}`} aria-label="Main navigation">
            {NAV.map((n) => (
              <a key={n.id} href={`#${n.id}`} className={active === n.id ? "active" : ""} onClick={() => setOpen(false)}>
                <small>{n.code}</small>
                <span>{n.label}</span>
              </a>
            ))}
            <span className="nav-cta" onClick={() => setOpen(false)}>
              {/* goes to the deck bar, where visitors pick English or French */}
              <Btn href="#deck" icon="down" size="sm">
                Sponsorship deck
              </Btn>
            </span>
          </nav>
          <button
            className={`nav-toggle ${open ? "open" : ""}`}
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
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
