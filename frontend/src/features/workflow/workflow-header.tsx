"use client";

import {
  ClipboardList,
  Database,
  FileBarChart,
  GitBranch,
  Inbox,
  LayoutDashboard,
  ListChecks,
  OctagonAlert,
  PackageCheck,
} from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { PageHeader } from "@/components/ui/page-header";
import { PageTabs, type PageTab } from "@/components/ui/page-tabs";
import { useMe } from "@/features/auth/use-me";

export type WorkflowTab =
  | "dashboard"
  | "myWork"
  | "workOrders"
  | "deliverables"
  | "proposals"
  | "dependencies"
  | "blockers"
  | "reports"
  | "rankingData";

const TABS: { key: WorkflowTab; href: string; icon: PageTab["icon"]; adminsOnly?: boolean }[] = [
  { key: "dashboard", href: "/work", icon: LayoutDashboard },
  { key: "myWork", href: "/work/my", icon: ListChecks },
  { key: "workOrders", href: "/work/orders", icon: ClipboardList },
  { key: "deliverables", href: "/work/deliverables", icon: PackageCheck },
  { key: "proposals", href: "/work/proposals", icon: Inbox },
  { key: "dependencies", href: "/work/dependencies", icon: GitBranch },
  { key: "blockers", href: "/work/blockers", icon: OctagonAlert },
  { key: "reports", href: "/work/reports", icon: FileBarChart },
  // The ranking data: the club admins only (decision of 25/11/2026), never shown to anybody else (guide §2.1).
  { key: "rankingData", href: "/work/ranking-data", icon: Database, adminsOnly: true },
];

/** The title of a work-module page and the module's tabs under it (guide §3: role-aware navigation). */
export function WorkflowHeader({
  current,
  title,
  code,
  description,
  children,
}: {
  current: WorkflowTab;
  /** Defaults to the tab's name. */
  title?: ReactNode;
  /** The code of the Work Order or the Deliverable, above its title. */
  code?: string | null;
  description?: string;
  /** Actions at the end of the title (buttons). */
  children?: ReactNode;
}) {
  const t = useTranslations("Workflow");
  const authMe = useMe();
  // Option B Strict Confidentiality: only Superusers, Ranking Admins (6E), Team Leads (4A), and Team Managers (4B).
  const canAccessQualityData = Boolean(authMe.data?.capabilities?.ranking?.can_manage_quality_inputs);
  const tabs = TABS.filter(({ adminsOnly }) => !adminsOnly || canAccessQualityData).map(({ key, href, icon }) => ({
    key,
    href,
    icon,
    label: t(`tabs.${key}`),
  }));
  return (
    <div className="space-y-4">
      <PageHeader
        eyebrow={code ? `${t("title")} · \u2066${code}\u2069` : t("title")}
        title={title ?? t(`tabs.${current}`)}
        description={description}
      >
        {children}
      </PageHeader>
      <PageTabs label={t("tabsLabel")} tabs={tabs} current={current} />
    </div>
  );
}
