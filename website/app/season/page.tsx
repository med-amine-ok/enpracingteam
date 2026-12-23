import type { Metadata } from "next";
import { Counter, Item, Reveal, Stagger } from "@/components/anim";
import { Plaque, TrophyPhotos } from "@/components/Trophy";
import { Btn, SectionHead } from "@/components/ui";
import { LAST_SEASON } from "@/lib/content";

export const metadata: Metadata = {
  title: "First season, first trophy",
  description: "ENP Racing Team at Formula Student UK 2026: Allan Staniforth Best Newcomer Award, rankings and recognition.",
  alternates: { canonical: "/season" },
};

const ordinal = (n: number) => (n % 100 >= 11 && n % 100 <= 13 ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th"));

function Rank({ rank, of }: { rank: number; of: number }) {
  return (
    <span className="board-val">
      <Counter value={rank} />
      <sup>{ordinal(rank)}</sup>
      <small>/ {of}</small>
    </span>
  );
}

export default function SeasonPage() {
  const { rankings, overall, stages, recognition } = LAST_SEASON;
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
              <Reveal className="board" delay={0.1}>
                <div className="board-head">
                  <span>Event</span>
                  <span>Ranking</span>
                </div>
                <ul className="board-rows">
                  {rankings.map((r, i) => (
                    <li key={r.key}>
                      <span className="board-pos-n">{String(i + 1).padStart(2, "0")}</span>
                      <span className="board-key">{r.key}</span>
                      <Rank {...r} />
                    </li>
                  ))}
                  <li className="board-total">
                    <span className="board-pos-n">FS</span>
                    <span className="board-key">{overall.key}</span>
                    <Rank {...overall} />
                  </li>
                </ul>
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
                <span className="stage-key">Chassis</span>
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
