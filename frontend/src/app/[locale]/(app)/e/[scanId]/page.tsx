import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { ScanPage } from "@/features/workshop/scan-page";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Workshop");
  return { title: t("title") };
}

// The address printed in the QR codes: it never changes, the labels are already stuck on the equipment.
export default function Page() {
  return (
    <Suspense>
      <ScanPage />
    </Suspense>
  );
}
