import type { Metadata } from "next";
import { Counter, Item, Reveal, Stagger } from "@/components/anim";
import Results from "@/components/Results";
import { Plaque, TrophyPhotos } from "@/components/Trophy";
import { Btn, SectionHead } from "@/components/ui";
import { LAST_SEASON } from "@/lib/content";

export const metadata: Metadata = {
  title: "First season, first trophy",
  description: "ENP Racing Team at Formula Student UK 2026: Allan Staniforth Best Newcomer Award, rankings and recognition.",
  alternates: { canonical: "/season" },
};

export default function SeasonPage() {
  const { stages, recognition } = LAST_SEASON;
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            as="h1"
            code="FS UK"
            name="Last season"
            meta="Silverstone · 2026"
            title={["First season.", "First trophy."]}
            desc="We won the Allan Staniforth Best Newcomer Award at Formula Student UK."
          />
          <div className="split split-top">
            <TrophyPhotos priority />
            <div className="season-side">
              <Reveal from="right">
                <Plaque />
              </Reveal>
              <Reveal delay={0.1}>
                <Results />
              </Reveal>
            </div>
          </div>
        </div>
      </section>

      <section className="section section-alt">
        <div className="wrap">
          <div className="season-lists">
            <Reveal className="stages">
              <h2 className="list-title">
                <span className="sec-code">STG</span> Scrutineering
              </h2>
              <div className="stage-row">
                <span className="stage-key">Chassis ticket</span>
                <span className="stage-ok">
                  <span className="check" aria-hidden /> {stages.chassis}
                </span>
              </div>
              <div className="stage-big">
                <span className="stage-key">Technical scrutineering</span>
                <div className="stage-num">
                  <Counter value={stages.scrutineering} />
                  <em>%</em>
                  <small>completed</small>
                </div>
                <div className="scrut-bar" aria-hidden>
                  <i style={{ width: `${stages.scrutineering}%` }} />
                </div>
              </div>
            </Reveal>
            <div>
              <h2 className="list-title">
                <span className="sec-code">REC</span> Recognition
              </h2>
              <Stagger as="ol" className="checklist">
                {recognition.map((a) => (
                  <Item as="li" key={a}>
                    <span className="check" aria-hidden />
                    {a}
                  </Item>
                ))}
              </Stagger>
            </div>
          </div>
          <Reveal className="btn-row after-wall">
            <Btn href="/car">See the car</Btn>
            <Btn href="/gallery" variant="ghost">
              Team photos
            </Btn>
          </Reveal>
        </div>
      </section>
    </main>
  );
}
