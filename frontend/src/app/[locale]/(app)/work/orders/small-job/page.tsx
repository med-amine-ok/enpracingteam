import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { NewSmallJob } from "@/features/workflow/orders/small-job-form";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("WorkOrders");
  return { title: t("smallJobTitle") };
}

export default function Page() {
  return <NewSmallJob />;
}
