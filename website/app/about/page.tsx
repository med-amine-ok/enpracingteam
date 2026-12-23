import type { Metadata } from "next";
import Image from "next/image";
import { Counter, Item, Reveal, Stagger, Tilt } from "@/components/anim";
import { Btn, SectionHead } from "@/components/ui";
import { ABOUT, ABOUT_PHOTOS, STATS } from "@/lib/content";

export const metadata: Metadata = {
  title: "About",
  description: "Who we are: engineering students of ENP Algiers building Algeria's first Formula Student car.",
  alternates: { canonical: "/about" },
};

export default function AboutPage() {
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            as="h1"
            code="ENP"
            name="Who we are"
            meta="ENP·RT · Algiers"
            title={["ENP students.", "One racing team."]}
            desc={ABOUT.statement}
          />
          <Stagger className="about-photos-grid">
            {ABOUT_PHOTOS.map((p) => (
              <Item key={p.src}>
                <Tilt className="photo-plate" max={5}>
                  <Image
                    src={p.src}
                    alt={p.alt}
                    fill
                    quality={92}
                    sizes="(max-width: 700px) 100vw, 50vw"
                    style={{ objectFit: "cover", objectPosition: p.pos }}
                  />
                  <span className="photo-cap">{p.caption}</span>
                </Tilt>
              </Item>
            ))}
          </Stagger>
        </div>
      </section>
      <section className="section section-alt">
        <div className="wrap split">
          <div>
            <Reveal as="p" className="lead">
              {ABOUT.p1}
            </Reveal>
            <Reveal as="p" className="lead" delay={0.1}>
              {ABOUT.p2}
            </Reveal>
            <Reveal className="btn-row" delay={0.2}>
              <Btn href="/team">Meet the team</Btn>
              <Btn href="/gallery" variant="ghost">
                Team photos
              </Btn>
            </Reveal>
          </div>
          <div className="readout readout-two">
            {STATS.map((s, i) => (
              <div className="readout-cell" key={s.label}>
                <span className="readout-id">T-0{i + 1}</span>
                <div className="readout-num">
                  <Counter value={s.value} />
                  <em>{s.suffix}</em>
                </div>
                <div className="readout-label">{s.label}</div>
                <span className="readout-ticks" aria-hidden />
              </div>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
