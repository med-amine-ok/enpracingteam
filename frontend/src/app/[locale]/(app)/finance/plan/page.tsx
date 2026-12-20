import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { BudgetPlanPage } from "@/features/finance/plan/budget-plan-page";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("FinancePlan");
  return { title: t("title") };
}

export default function Page() {
  return (
    <Suspense>
      <BudgetPlanPage />
    </Suspense>
  );
}
