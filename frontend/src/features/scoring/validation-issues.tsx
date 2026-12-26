"use client";

import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import type { ValidationIssue } from "./api";
import { NothingHere, useDecimal } from "./scoring-parts";

function issueKey(issue: ValidationIssue, index: number) {
  if (issue.kind === "weights") {
    return `weights-${issue.work_order}`;
  }
  if (issue.kind === "no_cutoff") {
    return `cutoff-${issue.season}`;
  }
  return `${issue.kind}-${issue.deliverable}-${index}`;
}

/** The season's missing or inconsistent scoring inputs (guide §14.1, screen 29), as the backend lists them. */
export function ValidationIssueList({ issues }: { issues: ValidationIssue[] }) {
  const t = useTranslations("Scoring");
  const decimal = useDecimal();
  if (issues.length === 0) {
    return <NothingHere>{t("issues.none")}</NothingHere>;
  }
  return (
    <ul className="divide-y divide-line">
      {issues.map((issue, index) => (
        <li
          key={issueKey(issue, index)}
          className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 px-4 py-3 text-sm sm:px-5"
        >
          <div className="min-w-0 flex-1 basis-56">
            {issue.kind === "no_cutoff" ? (
              <p className="text-ink">{t("issues.noCutoff")}</p>
            ) : (
              <>
                <p className="font-semibold break-words text-navy">
                  <bdi>{issue.code ? `${issue.code} — ${issue.title}` : issue.title}</bdi>
                </p>
                <p className="text-xs text-muted">
                  {issue.kind === "weights" ? (
                    t("issues.weightsTotal", { total: decimal(issue.total, 2) })
                  ) : (
                    <bdi>{issue.department}</bdi>
                  )}
                </p>
              </>
            )}
          </div>
          <Badge tone={issue.kind === "no_cutoff" || issue.kind === "weights" ? "danger" : "warning"}>
            {t(`issues.kind.${issue.kind}`)}
          </Badge>
        </li>
      ))}
    </ul>
  );
}
