import type { Metadata } from "next";
import Image from "next/image";
import { Gauge, Item, Parallax, Reveal, Stagger } from "@/components/anim";
import Projects from "@/components/Projects";
import Results from "@/components/Results";
import YearTabs from "@/components/YearTabs";
import { SectionHead } from "@/components/ui";
import { CAR, CAR_YEARS } from "@/lib/content";

export const metadata: Metadata = {
  title: "The car",
  description: "Car #19, Algeria's first Formula Student single-seater: specifications, results and the 2027 projects.",
  alternates: { canonical: "/car" },
};

const Y26 = CAR_YEARS.y2026;
const Y27 = CAR_YEARS.y2027;

function YearHead({ year, title, sub }: { year: string; title: string; sub: string }) {
  return (
    <div className="year-head">
      <span className="sec-code">{year}</span>
      <h2>{title}</h2>
      <span className="year-sub">{sub}</span>
    </div>
  );
}

export default function CarPage() {
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            as="h1"
            code="CAR"
            name="Our racing cars"
            meta="2026 → 2027"
            title={["Year by year.", "Built to race."]}
          />
          <Reveal from="scale" className="photo-plate car-banner">
            <Parallax amount={8}>
              <Image
                src="/gallery/pitlane-car.jpg"
                alt="Car #19 of ENP Racing Team in the Silverstone paddock"
                fill
                priority
                quality={92}
                sizes="(max-width: 1320px) 100vw, 1320px"
                style={{ objectFit: "cover", objectPosition: "50% 58%" }}
              />
            </Parallax>
            <span className="photo-cap">Car #19 · Silverstone 2026</span>
          </Reveal>

          <YearTabs
            years={[
              { year: Y26.year, label: Y26.title },
              { year: Y27.year, label: Y27.title },
            ]}
            panels={[
              <div key="26">
                <YearHead {...Y26} />
                <div className="cluster">
                  {CAR.specs.map((s) => (
                    <Gauge key={s.key} k={s.key} value={s.value} unit={s.unit} gauge={s.gauge} />
                  ))}
                  <div className="gearbox">
                    <div className="gearbox-gate" aria-hidden>
                      <span>+</span>
                      {[6, 5, 4, 3, 2, 1].map((g) => (
                        <i key={g}>{g}</i>
                      ))}
                      <i className="n">N</i>
                      <span>−</span>
                    </div>
                    <div>
                      <div className="gauge-key">{CAR.drivetrain.key}</div>
                      <b className="gearbox-val">RWD</b>
                      <p>6-speed sequential gearbox</p>
                    </div>
                  </div>
                </div>
                <Reveal className="car-results">
                  <Results scrutineering />
                </Reveal>
                <Stagger as="ul" className="checklist car-did">
                  {Y26.did.map((d) => (
                    <Item as="li" key={d}>
                      <span className="check" aria-hidden />
                      {d}
                    </Item>
                  ))}
                </Stagger>
              </div>,
              <div key="27">
                <YearHead {...Y27} />
                <Stagger as="ol" className="goals">
                  {Y27.goals.map((g, i) => (
                    <Item as="li" key={g}>
                      <span className="goal-n">G{i + 1}</span>
                      <p>{g}</p>
                    </Item>
                  ))}
                </Stagger>
                <Projects />
              </div>,
            ]}
          />
        </div>
      </section>
    </main>
  );
}
