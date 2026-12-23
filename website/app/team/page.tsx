import type { Metadata } from "next";
import { Reveal } from "@/components/anim";
import Structure from "@/components/Structure";
import { Btn, SectionHead } from "@/components/ui";

export const metadata: Metadata = {
  title: "Meet the team",
  description: "The departments of ENP Racing Team: the association and the Formula Student technical teams.",
  alternates: { canonical: "/team" },
};

export default function TeamPage() {
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            as="h1"
            code="ENP"
            name="Structure"
            meta="Season 2026|27"
            title={["Meet the team"]}
            desc="A president, a board, an executive bureau, six departments and a Formula Student team with five technical departments. Select a box to see who is in it."
          />
          <Structure />
          <Reveal className="after-wall">
            <Btn href="/gallery">Team photos</Btn>
          </Reveal>
        </div>
      </section>
    </main>
  );
}
