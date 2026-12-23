import type { Metadata } from "next";
import { Item, Reveal, Stagger } from "@/components/anim";
import { Icon, SectionHead } from "@/components/ui";
import { CONTACT_PEOPLE, SITE } from "@/lib/content";

export const metadata: Metadata = {
  title: "Contact",
  description: "Contact ENP Racing Team: people to call or email, social media and the workshop address in Algiers.",
  alternates: { canonical: "/contact" },
};

const phone = (p: string) => `+213 ${p.slice(1, 4)} ${p.slice(4, 6)} ${p.slice(6, 8)} ${p.slice(8)}`;

export default function ContactPage() {
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            as="h1"
            code="ENP"
            name="Contact"
            meta="Algiers"
            title={["Contact us"]}
            desc="Write to the team, or reach the right person directly."
          />
          <div className="contact-layout">
            <Stagger className="people">
              {CONTACT_PEOPLE.map((c) => (
                <Item className="person" key={c.email}>
                  <span className="person-role">{c.role}</span>
                  <h2 className="person-name">{c.name}</h2>
                  <a className="person-link" href={`tel:+213${c.phone.slice(1)}`}>
                    <Icon name="arrow" size={14} />
                    {phone(c.phone)}
                  </a>
                  <a className="person-link" href={`mailto:${c.email}`}>
                    <Icon name="arrow" size={14} />
                    {c.email}
                  </a>
                </Item>
              ))}
            </Stagger>

            <Reveal className="contact-side" from="right">
              <a className="contact-line" href={`mailto:${SITE.email}`}>
                <small>Team email</small>
                <b>{SITE.email}</b>
                <Icon name="arrow" />
              </a>
              <a className="contact-line" href={SITE.instagram} target="_blank" rel="noopener noreferrer">
                <small>Instagram</small>
                <b>@enp.rt</b>
                <Icon name="up-right" />
              </a>
              <a className="contact-line" href={SITE.linkedin} target="_blank" rel="noopener noreferrer">
                <small>LinkedIn</small>
                <b>ENP Racing Team</b>
                <Icon name="up-right" />
              </a>
              <a
                className="contact-line"
                href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(SITE.address)}`}
                target="_blank"
                rel="noopener noreferrer"
              >
                <small>Workshop</small>
                <b>{SITE.address}</b>
                <Icon name="up-right" />
              </a>
              <iframe
                className="contact-map"
                title="Map showing the ENP workshop in Algiers"
                src={`https://maps.google.com/maps?q=${encodeURIComponent(SITE.address)}&output=embed`}
                loading="lazy"
                referrerPolicy="no-referrer-when-downgrade"
              />
            </Reveal>
          </div>
        </div>
      </section>
    </main>
  );
}
