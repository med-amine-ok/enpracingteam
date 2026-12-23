import type { Metadata } from "next";
import Image from "next/image";
import { Item, Parallax, Reveal, SplitTitle, Stagger, Tilt } from "@/components/anim";
import HeroCanvas from "@/components/HeroCanvas";
import LogoWall from "@/components/LogoWall";
import { Plaque, TrophyPhotos } from "@/components/Trophy";
import { Btn, SectionHead } from "@/components/ui";
import { ABOUT, ABOUT_PHOTOS, CAR, PARTNERS, SITE } from "@/lib/content";

export const metadata: Metadata = { alternates: { canonical: "/" } };

const gold = PARTNERS.packs.find((p) => p.id === "gold")!;
const headline = CAR.specs.filter((s) => ["0–100 km/h", "Top speed", "Power"].includes(s.key));

export default function Home() {
  return (
    <main>
      <section className="home-hero">
        <Image
          src="/images/car-unveil.jpg"
          alt="ENP Racing Team presenting its first Formula Student car"
          fill
          priority
          quality={92}
          // on tall screens the crop is set by the height, so ask for a wider file than the screen
          sizes="(max-aspect-ratio: 3/2) 130vh, 100vw"
          className="home-hero-image"
        />
        <HeroCanvas />
        <div className="home-hero-shade" aria-hidden />
        <div className="wrap home-hero-content">
          <Reveal as="p" className="home-hero-kicker" from="left">
            Formula Student UK · Silverstone 2026
          </Reveal>
          <SplitTitle
            as="h1"
            delay={0.1}
            lines={[
              "From Algeria",
              <span key="to">
                to <em>Silverstone</em>
              </span>,
            ]}
          />
          <Reveal as="p" className="home-hero-copy" delay={0.3}>
            We are ENP Racing Team, engineering students building Algeria&apos;s first Formula Student single-seater.
          </Reveal>
          <Reveal className="home-hero-actions" delay={0.42}>
            <Btn href="/team">Meet the team</Btn>
            <Btn href="/car" variant="ghost">
              See the car
            </Btn>
          </Reveal>
        </div>
      </section>

      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            code="01"
            name="Formula Student"
            meta="IMechE · Silverstone"
            title={["A global", "engineering challenge"]}
            desc="University teams design, build and race a single-seater. The competition is organised by the Institution of Mechanical Engineers."
          />
          <Reveal>
            <Btn href={SITE.formulaStudent} external icon="up-right" variant="ghost">
              Official website
            </Btn>
          </Reveal>
        </div>
      </section>

      <section className="section section-alt">
        <div className="wrap split">
          <div>
            <SectionHead code="02" name="Who we are" title={["ENP students.", "One racing team."]} />
            <Reveal as="p" className="lead">
              {ABOUT.statement}
            </Reveal>
            <Reveal delay={0.1}>
              <Btn href="/about">See more</Btn>
            </Reveal>
          </div>
          <Stagger className="duo">
            {ABOUT_PHOTOS.slice(0, 2).map((p) => (
              <Item key={p.src}>
                <Tilt className="photo-plate">
                  <Image
                    src={p.src}
                    alt={p.alt}
                    fill
                    sizes="(max-width: 900px) 50vw, 25vw"
                    style={{ objectFit: "cover", objectPosition: p.pos }}
                  />
                  <span className="photo-cap">{p.caption}</span>
                </Tilt>
              </Item>
            ))}
          </Stagger>
        </div>
      </section>

      <section className="section section-base">
        <div className="wrap split split-flip">
          <Reveal from="left">
            <Tilt className="photo-plate photo-wide" max={4}>
              <Parallax amount={6}>
                <Image
                  src="/gallery/pitlane-car.jpg"
                  alt="Car #19 of ENP Racing Team in the Silverstone paddock"
                  fill
                  sizes="(max-width: 900px) 100vw, 50vw"
                  style={{ objectFit: "cover", objectPosition: "50% 58%" }}
                />
              </Parallax>
              <span className="photo-cap">Car #19 · Silverstone 2026</span>
            </Tilt>
          </Reveal>
          <div>
            <SectionHead code="03" name="Our racing cars" title={["Year by year.", "Built to race."]} />
            <Stagger as="ul" className="mini-specs">
              {headline.map((s) => (
                <Item as="li" key={s.key}>
                  <b>
                    {s.value}
                    <small>{s.unit}</small>
                  </b>
                  <span>{s.key}</span>
                </Item>
              ))}
            </Stagger>
            <Reveal>
              <Btn href="/car">See more</Btn>
            </Reveal>
          </div>
        </div>
      </section>

      <section className="section section-alt">
        <div className="wrap split">
          <div>
            <SectionHead code="04" name="Last season" title={["First season.", "First trophy."]} />
            <Reveal className="plaque-slot">
              <Plaque />
            </Reveal>
            <Reveal delay={0.1}>
              <Btn href="/season">See more</Btn>
            </Reveal>
          </div>
          <TrophyPhotos />
        </div>
      </section>

      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            code="05"
            name="Main sponsors"
            title={["Powered by."]}
            desc="Our gold partners help make the project possible."
          />
          <LogoWall partners={gold.partners} big />
          <Reveal className="after-wall">
            <Btn href="/partners">See all partners</Btn>
          </Reveal>
        </div>
      </section>
    </main>
  );
}
