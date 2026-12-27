import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { NewSmallJob } from "@/features/workflow/orders/small-job-form";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("WorkOrders");
  return { title: t("smallJobTitle") };
}

// ?project= is only known when the page is visited: read inside Suspense.
export default function Page() {
  return (
    <Suspense>
      <NewSmallJob />
    </Suspense>
  );
}
