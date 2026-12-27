import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { BomListPage } from "@/features/bom/bom-list-page";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Bom");
  return { title: t("title") };
}

export default function Page() {
  return (
    <Suspense>
      <BomListPage />
    </Suspense>
  );
}
