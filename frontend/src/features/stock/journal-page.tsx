"use client";

import { History } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { errorText } from "@/lib/error-text";
import type { JournalFilters, StockMovementType } from "./api";
import { useJournal } from "./queries";
import { MovementList, StockTabs } from "./stock-parts";

/** The stock journal: the latest movements of every line, by kind, or the viewer's own. */
export function JournalPage() {
  const t = useTranslations("Stock");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const [kind, setKind] = useState<StockMovementType | "all">("all");
  const [mine, setMine] = useState<"all" | "mine">("all");
  const filters: JournalFilters = {
    ...(kind !== "all" ? { type: kind } : {}),
    ...(mine === "mine" ? { mine: true } : {}),
  };
  const journal = useJournal(filters);

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("journal.intro")} />
      <StockTabs current="journal" />
      <div className="flex flex-wrap gap-3">
        <Segmented
          label={t("journal.kindLabel")}
          value={kind}
          onChange={setKind}
          options={[
            { value: "all", label: t("journal.all") },
            { value: "out", label: t("journal.out") },
            { value: "in", label: t("journal.in") },
            { value: "adjustment", label: t("journal.adjustment") },
          ]}
        />
        <Segmented
          label={t("journal.whoLabel")}
          value={mine}
          onChange={setMine}
          options={[
            { value: "all", label: t("journal.everyone") },
            { value: "mine", label: t("journal.mine") },
          ]}
        />
      </div>
      {journal.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(journal.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => journal.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !journal.data ? (
        <div className="space-y-2" aria-hidden="true">
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className="h-16 animate-pulse rounded-lg border border-line bg-surface" />
          ))}
        </div>
      ) : journal.data.length === 0 ? (
        <EmptyState icon={<History />} title={t("journal.empty")} />
      ) : (
        <Card flush>
          <p className="border-b border-line bg-canvas px-4 py-2.5 text-xs font-semibold text-muted sm:px-5">
            {t("journal.latest")}
          </p>
          <MovementList movements={journal.data} showPart />
        </Card>
      )}
    </PageShell>
  );
}

/** On a deliverable's page: the parts taken out of the stock for it (nothing shown when there are none). */
export function DeliverableStock({ deliverableId }: { deliverableId: number }) {
  const t = useTranslations("Stock");
  const journal = useJournal({ deliverable: deliverableId, type: "out" });
  if (!journal.data || journal.data.length === 0) {
    return null;
  }
  return (
    <Card flush title={t("deliverableCard.title")} description={t("deliverableCard.intro")}>
      <MovementList movements={journal.data} showPart showDeliverable={false} />
    </Card>
  );
}
