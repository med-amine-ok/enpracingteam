"use client";

import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { BomPanel } from "./bom-parts";
import { useBomCompleteness } from "./queries";

export function BomCompletenessPanel({ bomId, onClose }: { bomId: number; onClose: () => void }) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const query = useBomCompleteness(bomId, true);

  return (
    <BomPanel
      title={t("completeness.title")}
      onClose={onClose}
      badge={
        query.data ? (
          <Badge tone={query.data.is_ready_for_submission ? "success" : "warning"}>
            {query.data.is_ready_for_submission ? t("completeness.ready") : t("completeness.incomplete")}
          </Badge>
        ) : null
      }
    >
      {query.isError ? (
        <Alert tone="error">{errorText(query.error, tErrors)}</Alert>
      ) : !query.data ? (
        <div className="h-24 animate-pulse rounded-lg bg-canvas" aria-hidden="true" />
      ) : (
        <div className="space-y-4">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted">
                {t("completeness.pricedProgress", {
                  priced: String(query.data.priced_lines),
                  total: String(query.data.total_lines),
                })}
              </span>
              <span className="font-display text-lg leading-none font-bold text-navy tabular-nums" dir="ltr">
                {query.data.completion_pct}%
              </span>
            </div>
            <div
              role="meter"
              aria-label={t("completeness.barLabel")}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(query.data.completion_pct)}
              className="segments h-2.5 overflow-hidden rounded-xs bg-line"
            >
              <div
                className={cn("h-full", query.data.is_ready_for_submission ? "bg-green" : "bg-progress")}
                style={{ width: `${Math.min(100, query.data.completion_pct)}%` }}
              />
            </div>
          </div>

          <ul className="grid gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-2 xl:grid-cols-4">
            <Check label={t("completeness.unpricedBought")} count={query.data.unpriced_bought_line_ids.length} />
            <Check label={t("completeness.emptyMade")} count={query.data.empty_made_line_ids.length} />
            <Check label={t("completeness.unpricedCostItems")} count={query.data.unpriced_cost_item_ids.length} />
            <Check
              label={t("completeness.flaggedRows")}
              count={query.data.flagged_review_line_ids.length + query.data.flagged_review_cost_item_ids.length}
            />
          </ul>

          {query.data.missing_metadata_fields.length > 0 ? (
            <Alert tone="info">
              {t("completeness.missingMetadata", { fields: query.data.missing_metadata_fields.join(", ") })}
            </Alert>
          ) : null}
        </div>
      )}
    </BomPanel>
  );
}

function Check({ label, count }: { label: string; count: number }) {
  return (
    <li className="flex items-center justify-between gap-3 bg-surface px-4 py-3 text-sm">
      <span className="text-muted">{label}</span>
      <span className="inline-flex items-center gap-1.5 font-display text-xl leading-none font-bold text-navy tabular-nums">
        {count === 0 ? (
          <CheckCircle2 className="size-4 text-green" aria-hidden="true" />
        ) : (
          <AlertTriangle className="size-4 text-amber" aria-hidden="true" />
        )}
        {String(count)}
      </span>
    </li>
  );
}
