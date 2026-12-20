"use client";

import { BookOpen, Layers } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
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

export function BomStatusBadge({ status }: { status: BomStatus }) {
  const t = useTranslations("Bom");
  const tone =
    status === "approved" ? "success" : status === "in_review" ? "warning" : status === "draft" ? "info" : "neutral";
  return <Badge tone={tone}>{t(`status.${status}`)}</Badge>;
}

export function MakeBuyBadge({ value }: { value: MakeOrBuy }) {
  const t = useTranslations("Bom");
  return <Badge tone={value === "m" ? "warning" : "info"}>{t(`makeOrBuy.${value}`)}</Badge>;
}

export function CostTypeBadge({ type }: { type: CostItemType }) {
  const t = useTranslations("Bom");
  const tone = type === "P" ? "info" : type === "M" ? "warning" : type === "F" ? "neutral" : "success";
  return <Badge tone={tone}>{`${type} · ${t(`costType.${type}`)}`}</Badge>;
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
