"use client";

import { ChevronRight, TriangleAlert, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageShell } from "@/components/ui/page-shell";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { EngagementHeader, personName } from "./engagement-parts";
import { useCharterIssues, useEngagementRights, useFollowedMembers } from "./queries";

/** The members the viewer follows, each with their goals and this month's volunteering; the charter's issues. */
export function EngagementTeamPage() {
  const t = useTranslations("Engagement");
  const tErrors = useTranslations("Errors");
  const rights = useEngagementRights();
  const members = useFollowedMembers();
  const issues = useCharterIssues(Boolean(rights.data?.sees_all));

  return (
    <PageShell>
      <EngagementHeader current="team" />
      {rights.data?.sees_all ? (
        <Card flush title={t("charterTitle")} description={t("charterIntro")}>
          {issues.isError ? (
            <div className="p-4 sm:p-5">
              <Alert tone="error">{errorText(issues.error, tErrors)}</Alert>
            </div>
          ) : !issues.data ? (
            <div className="p-4 sm:p-5">
              <LinesPlaceholder lines={2} />
            </div>
          ) : issues.data.length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noCharterIssues")}</p>
          ) : (
            <ul className="divide-y divide-line">
              {issues.data.map((issue) => (
                <li key={issue.membership_id} className="space-y-1.5 px-4 py-3.5 sm:px-5">
                  <p className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm">
                    <TriangleAlert className="size-4 text-amber" aria-hidden="true" />
                    <Link href={`/members/${issue.member.id}`} className="font-semibold text-navy hover:text-racing">
                      <bdi>{personName(issue.member)}</bdi>
                    </Link>
                    <span className="text-muted">
                      <bdi>{issue.unit.name}</bdi> · <bdi>{issue.role}</bdi>
                    </span>
                  </p>
                  <ul className="list-disc space-y-1 ps-11 text-sm text-ink">
                    {issue.problems.map((problem) => (
                      <li key={problem}>{problem}</li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          )}
        </Card>
      ) : null}
      <Card flush title={t("followedTitle")} description={t("followedIntro")}>
        {members.isError ? (
          <div className="p-4 sm:p-5">
            <Alert tone="error">{errorText(members.error, tErrors)}</Alert>
          </div>
        ) : !members.data ? (
          <div className="p-4 sm:p-5">
            <LinesPlaceholder lines={3} />
          </div>
        ) : members.data.length === 0 ? (
          <EmptyState className="border-0" icon={<Users />} title={t("nobodyFollowed")} />
        ) : (
          <ul className="divide-y divide-line">
            {members.data.map((member) => (
              <li key={member.id}>
                <Link
                  href={`/members/${member.id}`}
                  className="group flex items-center gap-3 px-4 py-3 text-sm transition-colors hover:bg-canvas focus-visible:-outline-offset-2 sm:px-5"
                  aria-label={t("openSheetOf", { name: personName(member) })}
                >
                  <Avatar firstName={member.first_name} lastName={member.last_name} seed={member.id} size="sm" />
                  <span className="grid min-w-0 flex-1 gap-x-4 gap-y-1 md:grid-cols-[minmax(0,1fr)_12rem_13rem] md:items-center">
                    <bdi className="font-semibold break-words text-navy group-hover:text-racing rtl:text-right">
                      {personName(member)}
                    </bdi>
                    <span className="text-muted">{t("goalsCount", { count: member.goals })}</span>
                    <span>
                      {member.volunteered ? (
                        <Badge tone="success">{t("volunteeredBadge")}</Badge>
                      ) : (
                        <Badge tone="warning">{t("notVolunteeredBadge")}</Badge>
                      )}
                    </span>
                  </span>
                  <ChevronRight className="size-4 shrink-0 text-subtle rtl:rotate-180" aria-hidden="true" />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </PageShell>
  );
}
