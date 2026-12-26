"use client";

import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";
import type { PurchaseStatus } from "./api";
import { PurchaseStatusBadge } from "./badges";

const STEPS: PurchaseStatus[] = ["a_valider_chef", "a_valider_operations", "a_commander", "en_commande", "livre"];

type StepState = "done" | "current" | "next";

/** Where each of the five steps stands: a delivered request has them all behind it. */
function stateOf(index: number, status: PurchaseStatus): StepState {
  const current = STEPS.indexOf(status);
  if (index < current || status === "livre") {
    return "done";
  }
  return index === current ? "current" : "next";
}

const BARS: Record<StepState, string> = { done: "bg-green", current: "bg-progress", next: "bg-line" };

/** In a list: the status of a request over its five steps. A cancelled one has no step: only the word. */
export function PurchaseProgress({ status }: { status: PurchaseStatus }) {
  const t = useTranslations("Purchasing");
  if (status === "annule") {
    return <PurchaseStatusBadge status={status} />;
  }
  return (
    <div className="space-y-1.5">
      <p className="text-sm font-semibold text-ink">{t(`status.${status}`)}</p>
      <span className="flex w-full max-w-40 gap-1" aria-hidden="true">
        {STEPS.map((step, index) => (
          <span
            key={step}
            className={cn("h-2 flex-1 -skew-x-[18deg] rtl:skew-x-[18deg]", BARS[stateOf(index, status)])}
          />
        ))}
      </span>
    </div>
  );
}

/** The five steps of a request with their names, the current one marked (a cancelled request shows none). */
export function PurchaseSteps({ status }: { status: PurchaseStatus }) {
  const t = useTranslations("Purchasing");
  if (status === "annule") {
    return null;
  }
  return (
    <div className="@container">
      <ol aria-label={t("stepsLabel")} className="grid gap-1.5 @2xl:grid-cols-5 @2xl:gap-2">
        {STEPS.map((step, index) => {
          const state = stateOf(index, status);
          return (
            <li
              key={step}
              aria-current={state === "current" ? "step" : undefined}
              className={cn(
                "flex items-center gap-3 text-sm @2xl:flex-col @2xl:items-start @2xl:gap-2",
                state === "current" ? "font-bold text-navy" : state === "done" ? "font-medium text-ink" : "text-muted",
              )}
            >
              <span
                className={cn(
                  "h-5 w-2 shrink-0 -skew-x-[12deg] @2xl:h-2.5 @2xl:w-full @2xl:-skew-x-[18deg] rtl:skew-x-[12deg]",
                  "rtl:@2xl:skew-x-[18deg]",
                  BARS[state],
                )}
                aria-hidden="true"
              />
              <span className="flex items-start gap-1.5">
                <span className="sr-only">{`${index + 1}. `}</span>
                {t(`status.${step}`)}
                {state === "done" ? (
                  <>
                    <Check className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
                    <span className="sr-only">{t("stepDone")}</span>
                  </>
                ) : null}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
