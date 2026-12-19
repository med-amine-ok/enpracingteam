import Image from "next/image";
import Chrome from "@/components/Chrome";
import Partners from "@/components/Partners";
import PrototypeBonus from "@/components/PrototypeBonus";
import Structure from "@/components/Structure";
import Gallery from "@/components/Gallery";
import YearTabs from "@/components/YearTabs";
import { Btn, Icon, SectionHead } from "@/components/ui";
import {
  ABOUT,
  ABOUT_PHOTOS,
  CAR,
  CAR_YEARS,
  CONTACT_PEOPLE,
  LAST_SEASON,
  SITE,
  STATS,
  THIS_SEASON,
} from "@/lib/content";

const ordinal = (n: number) => (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th");

const Y26 = CAR_YEARS.y2026;
const Y27 = CAR_YEARS.y2027;

function TeamPhoto({
  photo,
  className,
}: {
  photo: (typeof ABOUT_PHOTOS)[number];
  className: string;
}) {
  return (
    <figure className={`collage-item ${className}`}>
      <div className="collage-inner">
        <Image
          src={photo.src}
          alt={photo.alt}
          fill
          quality={92}
          sizes="(max-width: 900px) 90vw, 34vw"
          style={{ objectFit: "cover", objectPosition: photo.pos }}
        />
      </div>
      <figcaption>{photo.caption}</figcaption>
    </figure>
  );
}

/** Instrument-cluster dial for a car specification. */
function Gauge({
  k,
  value,
  unit,
  gauge,
}: {
  k: string;
  value: number;
  unit: string;
  gauge: number;
}) {
  const angle = -90 + gauge * 180;
  return (
    <div className="gauge">
      <div className="gauge-dial">
        <svg viewBox="0 0 200 110" aria-hidden>
          <path className="gauge-track" d="M14 100 A86 86 0 0 1 186 100" />
          <path
            className="gauge-fill"
            d="M14 100 A86 86 0 0 1 186 100"
            pathLength={1}
            style={{ strokeDasharray: `${gauge} 1`, strokeDashoffset: gauge }}
          />
          {Array.from({ length: 21 }, (_, i) => {
            const a = Math.PI - (i / 20) * Math.PI;
            const r1 = i % 5 === 0 ? 66 : 72;
            return (
              <line
                key={i}
                x1={100 + Math.cos(a) * r1}
                y1={100 - Math.sin(a) * r1}
                x2={100 + Math.cos(a) * 78}
                y2={100 - Math.sin(a) * 78}
                className={i % 5 === 0 ? "major" : ""}
              />
            );
          })}
        </svg>
        <span
          className="gauge-needle"
          style={{ ["--a" as string]: `${angle}deg` }}
        />
        <span className="gauge-hub" />
      </div>
      <div className="gauge-read">
        <b>{value}</b>
        <span>{unit}</span>
      </div>
      <div className="gauge-key">{k}</div>
    </div>
  );
}

export default function Home() {
  return (
    <>
      <Chrome />

      <main>
        <section id="top" className="home-hero">
          <Image
            src="/images/car-unveil.jpg"
            alt="ENP Racing Team presenting its first Formula Student car"
            fill
            priority
            quality={92}
            sizes="100vw"
            className="home-hero-image"
          />
          <div className="home-hero-shade" aria-hidden />
          <div className="wrap home-hero-content">
            <p className="home-hero-kicker">Formula Student UK · Silverstone 2026</p>
            <h1>
              From Algeria
              <br />
              to <em>Silverstone</em>
            </h1>
            <p className="home-hero-copy">
              We are ENP Racing Team, engineering students building Algeria&apos;s
              first Formula Student single-seater.
            </p>
            <div className="home-hero-actions">
              <Btn href="#about">Meet the team</Btn>
              <Btn href="#car" variant="ghost">
                Explore the details
              </Btn>
            </div>
          </div>
        </section>

        {/* ---------------------------------------------------------------- WHAT IS FORMULA STUDENT */}
        <section id="formula-student" className="section fs">
          <div className="wrap">
            <SectionHead
              code="S01"
              name="Formula Student"
              meta="IMechE · Silverstone"
              title={["A global", "engineering challenge"]}
              desc="University teams design, build and race a single-seater. The competition is organised by the Institution of Mechanical Engineers."
            />
            <div className="formula-link">
              <p>Discover the competition, its events and how teams take part.</p>
              <Btn href={SITE.formulaStudent} external icon="up-right">
                Official Formula Student website
              </Btn>
            </div>
          </div>
        </section>

        {/* ---------------------------------------------------------------- WHO WE ARE */}
        <section id="about" className="section about">
          <div className="wrap">
            <SectionHead
              code="S02"
              name="Who we are"
              meta="ENP·RT · Algiers"
              title={["ENP students.", "One racing team."]}
            />

            <div className="about-intro">
              <div className="about-photos">
                <div className="collage collage-simple" aria-label="The team">
                  {ABOUT_PHOTOS.slice(0, 2).map((photo, i) => (
                    <TeamPhoto
                      key={photo.src}
                      photo={photo}
                      className={`c${i + 1}`}
                    />
                  ))}
                </div>
                <details className="more-details">
                  <summary className="view-more">View more team photos</summary>
                  <div className="about-more-photos">
                    {ABOUT_PHOTOS.slice(2).map((photo, i) => (
                      <TeamPhoto
                        key={photo.src}
                        photo={photo}
                        className={`c${i + 3}`}
                      />
                    ))}
                  </div>
                </details>
              </div>
              <div>
                <p className="statement">{ABOUT.statement}</p>
                <details className="more-details">
                  <summary className="view-more">View more about the team</summary>
                  <div className="about-more-copy">
                    <p>{ABOUT.p1}</p>
                    <p>{ABOUT.p2}</p>
                  </div>
                </details>
              </div>
            </div>

            <div className="readout-head">
              <span className="sec-code">DATA</span>
              <span>ENP Racing Team in numbers</span>
            </div>
            <div className="readout">
              {STATS.map((s, i) => (
                <div className="readout-cell" key={s.label}>
                  <span className="readout-id">T-0{i + 1}</span>
                  <div className="readout-num">
                    <span>{s.value}</span>
                    <em>{s.suffix}</em>
                  </div>
                  <div className="readout-label">{s.label}</div>
                  <span className="readout-ticks" aria-hidden />
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ---------------------------------------------------------------- THE CAR, year by year */}
        <section id="car" className="section car">
          <div className="wrap">
            <div className="car-intro">
              <SectionHead
                code="S03"
                name="Our racing cars"
                meta="2026 → 2027"
                title={["Year by year.", "Built to race."]}
              />
              <figure className="car-photo car-intro-photo">
                <Image
                  src="/gallery/pitlane-car.jpg"
                  alt="Car #19 of ENP Racing Team at the Silverstone paddock"
                  fill
                  sizes="(max-width: 860px) 100vw, 40vw"
                  style={{ objectFit: "cover", objectPosition: "50% 58%" }}
                />
                <figcaption>
                  <span className="cap-num">19</span>
                  <span>
                    ENP Racing Team
                    <small>Silverstone · 2026</small>
                  </span>
                </figcaption>
              </figure>
            <YearTabs
              years={[
                { year: Y26.year, label: Y26.title },
                { year: Y27.year, label: Y27.title },
              ]}
              panels={[
                <div key="26" className="year">
                  <div className="year-head">
                    <span className="sec-code">{Y26.year}</span>
                    <h3>{Y26.title}</h3>
                    <span className="year-sub">{Y26.sub}</span>
                  </div>
                  <p className="year-summary">
                    Built in Algeria and awarded Best Newcomer at Formula Student UK.
                  </p>
                  <details className="more-details car-spec-details">
                    <summary className="view-more">View car specifications</summary>
                    <div className="cluster">
                      {CAR.specs.map((s) => (
                        <Gauge
                          key={s.key}
                          k={s.key}
                          value={s.value}
                          unit={s.unit}
                          gauge={s.gauge}
                        />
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
                  </details>
                  <p className="car-drivetrain">
                    Rear-wheel drive · 6-speed sequential gearbox
                  </p>
                </div>,
                <div key="27" className="year">
                  <div className="year-head">
                    <span className="sec-code">{Y27.year}</span>
                    <h3>{Y27.title}</h3>
                    <span className="year-sub">{Y27.sub}</span>
                  </div>
                  <p className="year-summary">
                    A new combustion car, an electric car concept and an underwater robot.
                  </p>
                  <details className="more-details">
                    <summary className="view-more">View project details</summary>
                    <ol className="goals">
                      {Y27.goals.map((g, i) => (
                        <li key={g}>
                          <span className="goal-n">G{i + 1}</span>
                          <p>{g}</p>
                        </li>
                      ))}
                    </ol>
                    <div className="proj-grid">
                      {THIS_SEASON.map((p) => (
                        <article
                          className={`proj proj-${p.code.toLowerCase()}`}
                          key={p.code}
                        >
                          {p.code === "ROV" && (
                            <span className="water" aria-hidden>
                              <i className="water-caustics" />
                              <i className="water-wave" />
                              <i className="water-bubbles" />
                            </span>
                          )}
                          {p.code === "IC" && (
                            <span className="project-animation project-engine" aria-hidden>
                              <svg viewBox="0 0 260 150" fill="none">
                                <rect className="engine-case" x="32" y="24" width="156" height="91" rx="8" />
                                <path className="engine-head" d="M42 35h136M42 105h136" />
                                <g className="engine-cylinder">
                                  <rect x="47" y="38" width="27" height="48" rx="4" />
                                  <rect x="91" y="38" width="27" height="48" rx="4" />
                                  <rect x="135" y="38" width="27" height="48" rx="4" />
                                </g>
                                <g className="engine-pistons">
                                  <rect className="piston piston-one" x="52" y="48" width="17" height="11" rx="2" />
                                  <rect className="piston piston-two" x="96" y="48" width="17" height="11" rx="2" />
                                  <rect className="piston piston-three" x="140" y="48" width="17" height="11" rx="2" />
                                </g>
                                <path className="engine-crankshaft" d="M42 98h136" />
                                <path className="engine-rod engine-rod-one" d="M60 59v37" />
                                <path className="engine-rod engine-rod-two" d="M104 59v37" />
                                <path className="engine-rod engine-rod-three" d="M148 59v37" />
                                <g className="engine-crank">
                                  <circle className="engine-flywheel" cx="207" cy="98" r="22" />
                                  <path d="M207 82v16l12 8" />
                                  <circle cx="207" cy="98" r="4" />
                                </g>
                              </svg>
                            </span>
                          )}
                          {p.code === "EV" && (
                            <span className="project-animation project-battery" aria-hidden>
                              <svg viewBox="0 0 240 140" fill="none">
                                <path className="ev-circuit ev-circuit-one" d="M18 45h24l12 12h16m106 28h23l14-14h14" />
                                <path className="ev-circuit ev-circuit-two" d="M24 106h30l13-13h12m94-63h22l14 14h13" />
                                <rect className="ev-battery-case" x="65" y="34" width="112" height="74" rx="9" />
                                <path className="ev-terminal" d="M177 57h9v28h-9" />
                                <rect className="ev-cell ev-cell-one" x="76" y="46" width="22" height="50" rx="3" />
                                <rect className="ev-cell ev-cell-two" x="105" y="46" width="22" height="50" rx="3" />
                                <rect className="ev-cell ev-cell-three" x="134" y="46" width="22" height="50" rx="3" />
                                <path className="ev-bolt" d="m119 42-19 31h15l-7 25 31-39h-17l8-17z" />
                                <circle className="ev-node ev-node-one" cx="47" cy="45" r="3" />
                                <circle className="ev-node ev-node-two" cx="203" cy="87" r="3" />
                              </svg>
                            </span>
                          )}
                          <div className="proj-top">
                            <span className="proj-n">{p.n}</span>
                            <span className="proj-status">{p.status}</span>
                          </div>
                          <span className="proj-code">{p.code}</span>
                          <h3>{p.title}</h3>
                          <p>{p.text}</p>
                          <ul className="proj-tags">
                            {p.tags.map((t) => (
                              <li key={t}>{t}</li>
                            ))}
                          </ul>
                        </article>
                      ))}
                    </div>
                  </details>
                </div>,
              ]}
            />
            </div>
          </div>
        </section>

        {/* ---------------------------------------------------------------- LAST SEASON */}
        <section id="season" className="section silverstone">
          <div className="wrap">
            <SectionHead
              code="S04"
              name="Last season"
              meta="Silverstone · 2026"
              title={["First season.", "First trophy."]}
              desc="We won the Allan Staniforth Best Newcomer Award at Formula Student UK."
            />

            <div className="ss-grid">
              <figure className="ss-photo">
                <Image
                  src="/gallery/grid-team.jpg"
                  alt="The ENP Racing Team walking the Silverstone grid with car #19"
                  fill
                  sizes="(max-width: 900px) 100vw, 55vw"
                  style={{ objectFit: "cover" }}
                />
                <figcaption>
                  <span className="cap-num">FS UK</span>
                  <span>
                    Silverstone paddock
                    <small>July 2026</small>
                  </span>
                </figcaption>
              </figure>

              <div className="ss-side">
                <div className="plaque">
                  <span className="plaque-screw" />
                  <span className="plaque-screw" />
                  <span className="plaque-screw" />
                  <span className="plaque-screw" />
                  <small>Formula Student UK · 2026</small>
                  <b>{LAST_SEASON.award}</b>
                  <span className="plaque-rule" />
                  <span className="plaque-foot">
                    <span>Best first-time team</span>
                    <span>ENP Racing Team · #19</span>
                  </span>
                </div>

                <details className="more-details">
                  <summary className="view-more">View competition rankings</summary>
                  <div className="board">
                    <div className="board-head">
                      <span>Event</span>
                      <span>Ranking</span>
                    </div>
                    <ul className="board-rows">
                      {LAST_SEASON.rankings.map((r, i) => (
                        <li key={r.key}>
                          <span className="board-pos-n">{String(i + 1).padStart(2, "0")}</span>
                          <span className="board-key">{r.key}</span>
                          <span className="board-val">
                            <span>{r.rank}</span>
                            <sup>{ordinal(r.rank)}</sup>
                            <small>/ {r.of}</small>
                          </span>
                        </li>
                      ))}
                      <li className="board-total">
                        <span className="board-pos-n">FS</span>
                        <span className="board-key">{LAST_SEASON.overall.key}</span>
                        <span className="board-val">
                          <span>{LAST_SEASON.overall.rank}</span>
                          <sup>{ordinal(LAST_SEASON.overall.rank)}</sup>
                          <small>/ {LAST_SEASON.overall.of}</small>
                        </span>
                      </li>
                    </ul>
                  </div>
                </details>
              </div>
            </div>

            <details className="more-details">
              <summary className="view-more">View more season details</summary>
              <div className="season-lists">
                <div className="stages">
                  <h3 className="list-title">
                    <span className="sec-code">STG</span> Scrutineering
                  </h3>
                  <div className="stage-row">
                    <span className="stage-key">Chassis</span>
                    <span className="stage-ok">
                      <span className="check" aria-hidden /> {LAST_SEASON.stages.chassis}
                    </span>
                  </div>
                  <div className="stage-big">
                    <span className="stage-key">Technical scrutineering</span>
                    <div className="stage-num">
                      <span>{LAST_SEASON.stages.scrutineering}</span>
                      <em>%</em>
                      <small>completed</small>
                    </div>
                    <div className="scrut-bar" aria-hidden>
                      <i style={{ width: `${LAST_SEASON.stages.scrutineering}%` }} />
                    </div>
                  </div>
                </div>
                <div>
                  <h3 className="list-title">
                    <span className="sec-code">REC</span> Recognition
                  </h3>
                  <ol className="checklist">
                    {LAST_SEASON.recognition.map((a) => (
                      <li key={a}>
                        <span className="check" aria-hidden />
                        {a}
                      </li>
                    ))}
                  </ol>
                </div>
              </div>
            </details>
          </div>
        </section>

        {/* ---------------------------------------------------------------- GALLERY */}
        <section id="paddock" className="section gallery">
          <div className="wrap">
            <SectionHead
              code="S05"
              name="From the paddock"
              meta="@enp.rt"
              title={["Team photos"]}
              desc="A few moments from the workshop and the track."
            />
            <Gallery />
            <a
              className="ig-link"
              href={SITE.instagram}
              target="_blank"
              rel="noopener noreferrer"
            >
              <span>More on Instagram</span>
              <b>@enp.rt</b>
              <Icon name="up-right" />
            </a>
          </div>
        </section>

        {/* ---------------------------------------------------------------- STRUCTURE */}
        <section id="structure" className="section structure">
          <div className="wrap">
            <SectionHead
              code="S06"
              name="Structure"
              meta="Season 2026|27"
              title={["Meet the team"]}
              desc="Meet the department leads, then open a card to discover each team."
            />
            <Structure />
          </div>
        </section>

        {/* ---------------------------------------------------------------- PARTNERS */}
        <section id="partners" className="section partners">
          <div className="wrap">
            <SectionHead
              code="S07"
              name="Partners"
              meta="Partners"
              title={["Thank you."]}
              desc="Our partners help make the project possible."
            />

            <Partners />
            <div className="deck" id="deck">
              <span className="deck-icon" aria-hidden>
                <span>PDF</span>
              </span>
              <div className="deck-copy">
                <h3>Sponsorship deck</h3>
                <p>Learn more about the team and partnership opportunities.</p>
              </div>
              <div className="deck-ctas">
                <Btn href={SITE.dossier} download icon="down">
                  English
                </Btn>
                <Btn href={SITE.dossierFr} download icon="down" variant="ghost">
                  Français
                </Btn>
                <a
                  className="deck-mail"
                  href={`mailto:${SITE.email}?subject=Partnership%20with%20ENP%20Racing%20Team`}
                >
                  or talk to the team <Icon name="arrow" size={14} />
                </a>
              </div>
            </div>
          </div>
        </section>

        {/* ---------------------------------------------------------------- CONTACT */}
        <section id="contact" className="section contact">
          <div className="wrap">
            <div className="sec-bar contact-sec-bar">
              <span className="sec-code">S08</span>
              <span className="sec-name">Contact</span>
              <span className="sec-ruler" aria-hidden />
            </div>
            <h2 className="contact-big">Contact us</h2>
            <div className="contact-grid">
              <a className="contact-row" href={`mailto:${SITE.email}`}>
                <small>Email</small>
                <b>{SITE.email}</b>
                <Icon name="arrow" />
              </a>
              <a
                className="contact-row"
                href={SITE.instagram}
                target="_blank"
                rel="noopener noreferrer"
              >
                <small>Instagram</small>
                <b>@enp.rt</b>
                <Icon name="up-right" />
              </a>
              <a
                className="contact-row"
                href={SITE.linkedin}
                target="_blank"
                rel="noopener noreferrer"
              >
                <small>LinkedIn</small>
                <b>ENP Racing Team</b>
                <Icon name="up-right" />
              </a>
              <div className="contact-row">
                <small>Workshop</small>
                <b>{SITE.address}</b>
              </div>
            </div>
            <div className="contact-map">
              <iframe
                title="Map showing the ENP workshop in Algiers"
                src={`https://maps.google.com/maps?q=${encodeURIComponent(SITE.address)}&output=embed`}
                loading="lazy"
                referrerPolicy="no-referrer-when-downgrade"
              />
            </div>
            <details className="more-details">
              <summary className="view-more">View contact people</summary>
              <div className="people">
                {CONTACT_PEOPLE.map((c) => (
                  <div className="person" key={c.email}>
                    <span className="person-role">{c.role}</span>
                    <b className="person-name">{c.name}</b>
                    <a className="person-link" href={`mailto:${c.email}`}>
                      <Icon name="arrow" size={14} />
                      {c.email}
                    </a>
                    <a className="person-link" href={`tel:+213${c.phone.slice(1)}`}>
                      <Icon name="arrow" size={14} />
                      {`+213 ${c.phone.slice(1, 4)} ${c.phone.slice(4, 6)} ${c.phone.slice(6, 8)} ${c.phone.slice(8)}`}
                    </a>
                  </div>
                ))}
              </div>
            </details>
          </div>
        </section>
        <PrototypeBonus />
      </main>

      <div className="checker" aria-hidden />
      <footer className="footer">
        <div className="wrap footer-inner">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/brand/logo-light-ink.png"
            alt="ENP Racing Team"
            className="footer-logo"
          />
          <div className="footer-cols">
            <span>© 2026 ENP Racing Team · {SITE.school}</span>
            <span>Built by students, for the track.</span>
            <a href="#top">Back to the grid</a>
          </div>
        </div>
      </footer>
    </>
  );
}
