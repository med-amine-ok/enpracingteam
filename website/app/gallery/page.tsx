import type { Metadata } from "next";
import { Reveal } from "@/components/anim";
import Gallery from "@/components/Gallery";
import { Btn, SectionHead } from "@/components/ui";
import { SITE } from "@/lib/content";

export const metadata: Metadata = {
  title: "Team photos",
  description: "ENP Racing Team in the workshop, in the paddock and on the Silverstone grid.",
  alternates: { canonical: "/gallery" },
};

export default function GalleryPage() {
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead
            as="h1"
            code="ENP"
            name="From the paddock"
            meta="@enp.rt"
            title={["Team photos"]}
            desc="A few moments from the workshop and the track."
          />
          <Gallery />
          <Reveal className="btn-row after-wall">
            <Btn href={SITE.instagram} external icon="up-right">
              More on Instagram
            </Btn>
            <Btn href="/team" variant="ghost">
              Meet the team
            </Btn>
          </Reveal>
        </div>
      </section>
    </main>
  );
}
