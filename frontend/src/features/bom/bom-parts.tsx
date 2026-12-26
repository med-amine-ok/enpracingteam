"use client";

import { BookOpen, Layers, X } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageTabs } from "@/components/ui/page-tabs";
import type { BomCurrency, BomStatus, CostItemType, MakeOrBuy } from "./api";

const TABS = [
  { key: "list", href: "/bom", icon: Layers },
  { key: "rateCatalog", href: "/bom/rate-catalog", icon: BookOpen },
] as const;

export function BomTabs({ current }: { current: (typeof TABS)[number]["key"] }) {
  const t = useTranslations("Bom");
  return (
    <PageTabs
      label={t("sectionsNav")}
      tabs={TABS.map((tab) => ({ ...tab, label: t(`tabs.${tab.key}`) }))}
      current={current}
    />
  );
}

/** A tool opened under the header of the workspace (completeness, purchases), with its own closing button. */
export function BomPanel({
  title,
  description,
  badge,
  action,
  onClose,
  children,
}: {
  title: string;
  description?: string;
  badge?: ReactNode;
  action?: ReactNode;
  onClose: () => void;
  children: ReactNode;
}) {
  const t = useTranslations("Bom");
  return (
    <section
      aria-label={title}
      className="space-y-4 rounded-lg border border-t-[3px] border-line border-t-navy bg-surface p-4 shadow-card sm:p-5"
    >
      <header className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h2 className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
                <span className="heading-mark" aria-hidden="true" />
                {title}
              </h2>
              {badge}
            </div>
            {description ? <p className="text-sm text-muted">{description}</p> : null}
          </div>
          {action}
        </div>
        <Button size="sm" variant="ghost" className="-me-2 -mt-1 shrink-0" aria-label={t("close")} onClick={onClose}>
          <X className="size-4" aria-hidden="true" />
        </Button>
      </header>
      {children}
    </section>
  );
}

export function BomStatusBadge({ status }: { status: BomStatus }) {
  const t = useTranslations("Bom");
  const tone =
    status === "approved" ? "success" : status === "in_review" ? "warning" : status === "draft" ? "info" : "neutral";
  return <Badge tone={tone}>{t(`status.${status}`)}</Badge>;
}

export function MakeBuyBadge({ value }: { value: MakeOrBuy }) {
  const t = useTranslations("Bom");
  return <Badge tone={value === "m" ? "strong" : "info"}>{t(`makeOrBuy.${value}`)}</Badge>;
}

export function CostTypeBadge({ type }: { type: CostItemType }) {
  const t = useTranslations("Bom");
  // A kind, not a state: no green, amber or red, which mean one.
  return <Badge tone="neutral">{`${type} · ${t(`costType.${type}`)}`}</Badge>;
}

const CURRENCY_SUFFIX: Record<BomCurrency, string> = {
  EUR: "€",
  GBP: "£",
  USD: "$",
  DZD: "DA",
};

/** Formats a BOM cost in Latin digits with up to 2 decimal places and the BOM's currency. */
export function useBomMoney() {
  const format = useFormatter();
  return (amount: string | number | null | undefined, currency: BomCurrency) => {
    if (amount === null || amount === undefined || amount === "") {
      return "—";
    }
    const num = Number(amount);
    if (Number.isNaN(num)) {
      return "—";
    }
    const formatted = format.number(num, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
      numberingSystem: "latn",
    });
    return `${formatted} ${CURRENCY_SUFFIX[currency] ?? currency}`;
  };
}

export function useBomNumber() {
  const format = useFormatter();
  return (value: string | number | null | undefined, maxDecimals = 2) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const num = Number(value);
    if (Number.isNaN(num)) {
      return "—";
    }
    return format.number(num, { maximumFractionDigits: maxDecimals, numberingSystem: "latn" });
  };
}
