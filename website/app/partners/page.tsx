import type { Metadata } from "next";
import { Reveal } from "@/components/anim";
import DeckBar from "@/components/DeckBar";
import LogoWall from "@/components/LogoWall";
import { SectionHead } from "@/components/ui";
import { PARTNERS } from "@/lib/content";

export const metadata: Metadata = {
  title: "Partners",
  description: "The gold, silver and bronze partners of ENP Racing Team, and our sponsorship deck in English and French.",
  alternates: { canonical: "/partners" },
};

export default function PartnersPage() {
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            as="h1"
            code="ENP"
            name="Partners"
            title={["Thank you."]}
            desc="Our partners help make the project possible."
          />
          <DeckBar />
          {PARTNERS.packs.map((pack) => (
            <section className="pack" key={pack.id} style={{ ["--accent" as string]: pack.accent }}>
              <Reveal className="pack-head" from="left">
                <span className="pack-medal" aria-hidden />
                <h2>{pack.name}</h2>
                <p>{pack.perks}</p>
                <span className="pack-count">{pack.partners.length} partners</span>
              </Reveal>
              <LogoWall partners={pack.partners} big={pack.id === "gold"} />
            </section>
          ))}
        </div>
      </section>
    </main>
  );
}
