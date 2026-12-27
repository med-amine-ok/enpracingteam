"use client";

import { useFormatter, useTranslations } from "next-intl";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import type { Currency } from "@/features/purchasing/api";
import type { SponsorAmounts, Sponsorship, SponsorshipStatus, SponsorshipType } from "./api";

const STATUS_TONES: Record<SponsorshipStatus, BadgeTone> = {
  prospect: "neutral",
  contacted: "info",
  negotiating: "warning",
  confirmed: "success",
  received: "strong",
  ended: "neutral",
  declined: "neutral",
};

export function SponsorStatusBadge({ status }: { status: SponsorshipStatus }) {
  const t = useTranslations("Sponsors");
  return <Badge tone={STATUS_TONES[status]}>{t(`status.${status}`)}</Badge>;
}

/** "Finances, Matériel" */
export function useTypeNames() {
  const t = useTranslations("Sponsors");
  return (types: SponsorshipType[]) => types.map((type) => t(`type.${type}`)).join(t("comma"));
}

/** An amount in its currency, without the cents when there are none: "300 000 DA", "1 200 €". */
export function useAmount() {
  const t = useTranslations("Finance");
  const format = useFormatter();
  return (amount: string | number, currency: Currency) => {
    const value = Number(amount);
    const digits = Number.isInteger(value) ? 0 : 2;
    const options = { minimumFractionDigits: digits, maximumFractionDigits: digits, numberingSystem: "latn" } as const;
    return currency === "DZD"
      ? t("money", { amount: format.number(value, options) })
      : format.number(value, { ...options, style: "currency", currency });
  };
}

/** One line per currency: two currencies are never added up. "—" when there is nothing. */
export function Amounts({ amounts, of }: { amounts: SponsorAmounts[]; of: "agreed" | "in_hand" | "expected" }) {
  const amount = useAmount();
  const shown = amounts.filter((row) => Number(row[of]) > 0);
  if (shown.length === 0) {
    return <>—</>;
  }
  return shown.map((row) => (
    <span key={row.currency} className="block whitespace-nowrap">
      {amount(row[of], row.currency)}
    </span>
  ));
}

/** Who follows the sponsor: a member, or somebody outside the ERP. */
export function inChargeOf(sponsor: Pick<Sponsorship, "managed_by" | "managed_by_name">) {
  return sponsor.managed_by
    ? `${sponsor.managed_by.first_name} ${sponsor.managed_by.last_name}`
    : sponsor.managed_by_name;
}
