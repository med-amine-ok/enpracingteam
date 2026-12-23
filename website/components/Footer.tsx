import Link from "next/link";
import { NAV, SITE } from "@/lib/content";

export default function Footer() {
  return (
    <div className="site-foot">
      <div className="checker" aria-hidden />
      <footer className="footer">
        <div className="wrap footer-inner">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/logo-light-ink.png" alt="ENP Racing Team" className="footer-logo" loading="lazy" />
          <nav className="footer-nav" aria-label="Footer">
            {NAV.map((n) => (
              <Link key={n.href} href={n.href}>
                {n.label}
              </Link>
            ))}
          </nav>
          <div className="footer-cols">
            <a href={`mailto:${SITE.email}`}>{SITE.email}</a>
            <a href={SITE.instagram} target="_blank" rel="noopener noreferrer">
              Instagram
            </a>
            <a href={SITE.linkedin} target="_blank" rel="noopener noreferrer">
              LinkedIn
            </a>
            <span>© 2026 ENP Racing Team · {SITE.school}</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
