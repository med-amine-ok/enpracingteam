import Image from "next/image";
import { Parallax, Reveal, Tilt } from "@/components/anim";
import { LAST_SEASON } from "@/lib/content";

/** The Best Newcomer trophy at Silverstone, with the whole team beside it. */
export function TrophyPhotos({ priority }: { priority?: boolean }) {
  return (
    <div className="trophy-photos">
      <Reveal from="left" className="trophy-main">
        <Tilt className="photo-plate">
          <Image
            src="/images/trophy.jpg"
            alt="An ENP Racing Team member holding the Allan Staniforth Best Newcomer trophy at Silverstone"
            fill
            priority={priority}
            quality={92}
            sizes="(max-width: 700px) 100vw, 30vw"
            style={{ objectFit: "cover", objectPosition: "50% 45%" }}
          />
          <span className="photo-cap">The trophy · July 2026</span>
        </Tilt>
      </Reveal>
      <Reveal from="up" delay={0.12} className="trophy-team">
        <div className="photo-plate">
          <Parallax amount={6}>
            <Image
              src="/images/team-garage.jpg"
              alt="The whole ENP Racing Team with car #19 and the Algerian flag outside garage 7 at Silverstone"
              fill
              quality={92}
              sizes="(max-width: 700px) 100vw, 40vw"
              style={{ objectFit: "cover", objectPosition: "50% 70%" }}
            />
          </Parallax>
          <span className="photo-cap">The team that won it</span>
        </div>
      </Reveal>
    </div>
  );
}

export function Plaque() {
  return (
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
  );
}
