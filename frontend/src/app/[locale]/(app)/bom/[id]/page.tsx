import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { BomWorkspacePage } from "@/features/bom/bom-workspace-page";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Bom");
  return { title: t("workspaceTitle") };
}

export default function Page() {
  return (
    <Suspense>
      <BomWorkspacePage />
    </Suspense>
  );
}
