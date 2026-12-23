import { Btn, SectionHead } from "@/components/ui";

export default function NotFound() {
  return (
    <main className="page">
      <section className="section section-base">
        <div className="wrap">
          <SectionHead as="h1" code="404" name="Off track" title={["Page not found"]} desc="This page does not exist or has moved." />
          <Btn href="/">Back to home</Btn>
        </div>
      </section>
    </main>
  );
}
