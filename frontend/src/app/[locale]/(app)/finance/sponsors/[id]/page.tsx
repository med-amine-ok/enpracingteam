import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { SponsorView } from "@/features/finance/sponsors/sponsor-view";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Sponsors");
  return { title: t("title") };
}

// What depends on the address (its id, its parameters) is read inside Suspense.
export default function Page() {
  return (
    <Suspense>
      <SponsorView />
    </Suspense>
  );
}
