import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { RateCatalogPage } from "@/features/bom/rate-catalog-page";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Bom");
  return { title: t("rateCatalog.title") };
}

export default function Page() {
  return (
    <Suspense>
      <RateCatalogPage />
    </Suspense>
  );
}
