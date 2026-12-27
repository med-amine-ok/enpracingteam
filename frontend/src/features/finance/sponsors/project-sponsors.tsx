"use client";

import { useTranslations } from "next-intl";
import { Card } from "@/components/ui/card";
import { useMe } from "@/features/auth/use-me";
import { Link } from "@/i18n/navigation";
import { useFinanceSummary } from "../queries";
import { useSponsors } from "./queries";
import { SponsorStatusBadge } from "./sponsor-parts";

/** On the page of a project: the sponsors who support it, for those who follow the sponsors. */
export function ProjectSponsors({ projectId }: { projectId: number }) {
  const t = useTranslations("Sponsors");
  const me = useMe();
  const summary = useFinanceSummary(undefined, me.data?.capabilities?.can_access_finance ?? false);
  const manage = summary.data?.can_manage_sponsors ?? false;
  const sponsors = useSponsors({ project: projectId, page_size: 100 }, manage);
  if (!manage || !sponsors.data || sponsors.data.results.length === 0) {
    return null;
  }
  return (
    <Card flush title={t("title")}>
      <ul className="divide-y divide-line">
        {sponsors.data.results.map((sponsor) => (
          <li key={sponsor.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm sm:px-5">
            <Link href={`/finance/sponsors/${sponsor.id}`} className="min-w-0 font-medium text-ink hover:text-racing">
              <bdi className="break-words">{sponsor.sponsor_name}</bdi>
            </Link>
            <SponsorStatusBadge status={sponsor.status} />
          </li>
        ))}
      </ul>
    </Card>
  );
}
