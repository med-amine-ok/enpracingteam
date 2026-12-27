"use client";

import {
  Box,
  CalendarDays,
  ClipboardList,
  Cog,
  Cpu,
  Drill,
  Hammer,
  HardHat,
  Ruler,
  ShieldCheck,
  UserRound,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { PageTabs } from "@/components/ui/page-tabs";
import type { Equipment, EquipmentCategory, EquipmentStatus, LoanStatus } from "./api";
import { useLoans, useWorkshopRights } from "./queries";

const CATEGORY_ICONS: Record<EquipmentCategory, LucideIcon> = {
  machine: Cog,
  power_tool: Drill,
  hand_tool: Wrench,
  measuring: Ruler,
  electronics: Cpu,
  safety: HardHat,
  other: Box,
};

const STATUS_TONES: Record<EquipmentStatus, BadgeTone> = {
  available: "success",
  borrowed: "info",
  maintenance: "warning",
  out_of_service: "danger",
  retired: "neutral",
};

const LOAN_TONES: Record<LoanStatus, BadgeTone> = {
  requested: "warning",
  refused: "danger",
  cancelled: "neutral",
  out: "info",
  returned: "success",
};

export function EquipmentStatusBadge({ status }: { status: EquipmentStatus }) {
  const t = useTranslations("Workshop");
  return <Badge tone={STATUS_TONES[status]}>{t(`status.${status}`)}</Badge>;
}

/** The drawing of its category, in a grey square. */
export function CategoryIcon({ category }: { category: EquipmentCategory }) {
  const Icon = CATEGORY_ICONS[category];
  return (
    <span
      className="grid size-10 shrink-0 place-items-center rounded-md border border-line bg-canvas text-navy"
      aria-hidden="true"
    >
      <Icon className="size-5" strokeWidth={1.75} />
    </span>
  );
}

/** What it asks of the viewer: a certification (which they may have), to stay in the workshop. */
export function EquipmentRules({ item }: { item: Equipment }) {
  const t = useTranslations("Workshop");
  return (
    <>
      {item.requires_certification ? (
        <Badge tone={item.certified ? "success" : "warning"}>
          <ShieldCheck className="size-3.5" aria-hidden="true" />
          {item.certified ? t("certified") : t("certificationRequired")}
        </Badge>
      ) : null}
      {!item.loanable ? <Badge tone="neutral">{t("staysInWorkshop")}</Badge> : null}
    </>
  );
}

export function LoanStatusBadge({ status }: { status: LoanStatus }) {
  const t = useTranslations("Workshop");
  return <Badge tone={LOAN_TONES[status]}>{t(`loanStatus.${status}`)}</Badge>;
}

/** "22 oct. 2026, 14:00 – 16:00": a slot in the reader's language. */
export function useSlot() {
  const format = useFormatter();
  return (from: string, to: string) =>
    format.dateTimeRange(new Date(from), new Date(to), {
      dateStyle: "medium",
      timeStyle: "short",
      numberingSystem: "latn",
    });
}

/** "22 oct. 2026": a date of the API ("YYYY-MM-DD") or a moment. */
export function useDay() {
  const format = useFormatter();
  return (value: string) => format.dateTime(new Date(value), { dateStyle: "medium", numberingSystem: "latn" });
}

export function personName(person: { first_name: string; last_name: string }) {
  return `${person.first_name} ${person.last_name}`;
}

/** Equipment | My bookings and loans | Loans to handle (the managers, with how many await them). */
export function WorkshopTabs({ current }: { current: "equipment" | "calendar" | "mine" | "loans" }) {
  const t = useTranslations("Workshop");
  const rights = useWorkshopRights();
  const manage = rights.data?.manage ?? false;
  const requested = useLoans({ status: "requested" }, manage);
  const pending = requested.data?.length ?? 0;
  const tabs = [
    { key: "equipment", href: "/workshop", icon: Hammer, label: t("equipmentTab") },
    { key: "calendar", href: "/workshop/calendar", icon: CalendarDays, label: t("calendarTab") },
    { key: "mine", href: "/workshop/mine", icon: UserRound, label: t("mineTab") },
    ...(manage
      ? [
          {
            key: "loans",
            href: "/workshop/loans",
            icon: ClipboardList,
            label: pending > 0 ? t("loansTabCount", { count: String(pending) }) : t("loansTab"),
          },
        ]
      : []),
  ];
  return <PageTabs label={t("tabsNav")} tabs={tabs} current={current} />;
}
