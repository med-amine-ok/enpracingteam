import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { LabelsPage } from "@/features/workshop/labels-page";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Workshop");
  return { title: t("labels.title") };
}

// The items chosen beforehand are in the address (?ids=): it is read inside Suspense.
export default function Page() {
  return (
    <Suspense>
      <LabelsPage />
    </Suspense>
  );
}
