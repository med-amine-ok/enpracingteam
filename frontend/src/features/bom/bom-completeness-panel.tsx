"use client";

import { AlertTriangle, CheckCircle2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { errorText } from "@/lib/error-text";
import { useBomCompleteness } from "./queries";

export function BomCompletenessPanel({ bomId, onClose }: { bomId: number; onClose: () => void }) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const query = useBomCompleteness(bomId, true);

  return (
    <section
      aria-label={t("completeness.title")}
      className="space-y-4 rounded-xl border border-line bg-surface p-5 shadow-card"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-base font-semibold text-ink">{t("completeness.title")}</h2>
          {query.data ? (
            <Badge tone={query.data.is_ready_for_submission ? "success" : "warning"}>
              {query.data.is_ready_for_submission ? t("completeness.ready") : t("completeness.incomplete")}
            </Badge>
          ) : null}
        </div>
        <Button size="sm" variant="ghost" aria-label={t("close")} onClick={onClose}>
          <X className="size-4" aria-hidden="true" />
        </Button>
      </div>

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
              <span className="font-semibold text-ink tabular-nums">{query.data.completion_pct}%</span>
            </div>
            <div
              role="meter"
              aria-label={t("completeness.barLabel")}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(query.data.completion_pct)}
              className="h-2 overflow-hidden rounded-full bg-canvas ring-1 ring-line ring-inset"
            >
              <div
                className={query.data.is_ready_for_submission ? "h-full bg-success" : "h-full bg-warning"}
                style={{ width: `${Math.min(100, query.data.completion_pct)}%` }}
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <MetricPill label={t("completeness.unpricedBought")} count={query.data.unpriced_bought_line_ids.length} />
            <MetricPill label={t("completeness.emptyMade")} count={query.data.empty_made_line_ids.length} />
            <MetricPill label={t("completeness.unpricedCostItems")} count={query.data.unpriced_cost_item_ids.length} />
            <MetricPill
              label={t("completeness.flaggedRows")}
              count={query.data.flagged_review_line_ids.length + query.data.flagged_review_cost_item_ids.length}
            />
          </div>

          {query.data.missing_metadata_fields.length > 0 ? (
            <Alert tone="info">
              {t("completeness.missingMetadata", { fields: query.data.missing_metadata_fields.join(", ") })}
            </Alert>
          ) : null}
        </div>
      )}
    </section>
  );
}

function MetricPill({ label, count }: { label: string; count: number }) {
  return (
    <div className="flex items-center justify-between gap-2 rounded-lg border border-line bg-canvas px-3 py-2 text-xs">
      <span className="text-muted">{label}</span>
      <span className="inline-flex items-center gap-1 font-semibold text-ink tabular-nums">
        {count === 0 ? (
          <CheckCircle2 className="size-3.5 text-success" aria-hidden="true" />
        ) : (
          <AlertTriangle className="size-3.5 text-warning" aria-hidden="true" />
        )}
        {count}
      </span>
    </div>
  );
}
