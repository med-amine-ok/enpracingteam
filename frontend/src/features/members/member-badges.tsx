"use client";

import { useTranslations } from "next-intl";
import type { Membership, MemberStatus } from "./api";
import { Badge } from "@/components/ui/badge";

export function StatusBadge({ status }: { status: MemberStatus | undefined }) {
  const t = useTranslations("Member");
  const value = status ?? "active";
  return <Badge tone={value === "active" ? "success" : "neutral"}>{t(`statuses.${value}`)}</Badge>;
}

/** "Primary membership" and "Level: Main / Junior", when they apply. */
export function MembershipBadges({ membership }: { membership: Membership }) {
  const t = useTranslations("Member");
  const level =
    membership.member_level === "main" || membership.member_level === "junior" ? membership.member_level : null;
  return (
    <>
      {membership.is_primary ? <Badge tone="info">{t("primary")}</Badge> : null}
      {level ? <Badge>{t("level", { level: t(`levels.${level}`) })}</Badge> : null}
    </>
  );
}
