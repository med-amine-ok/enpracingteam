"use client";

import { useMemberAdding, useMemberManage, useUnitLivery } from "@/features/members/use-members";
import {
  AlertTriangle,
  Briefcase,
  CalendarDays,
  GraduationCap,
  HandHeart,
  Link2,
  Pencil,
  ShieldAlert,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import type { ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageShell } from "@/components/ui/page-shell";
import { useMe } from "@/features/auth/use-me";
import { StatusBadge } from "@/features/members/member-badges";
import { MemberHero } from "@/features/members/member-hero";
import { currentMemberships } from "@/features/members/memberships";
import { useScore } from "@/features/ranking/ranking-parts";
import { MemberHealthBadge } from "@/features/team/team-parts";
import { DeliverableStatusBadge } from "@/features/workflow/badges";
import { Fact } from "@/features/workflow/summary-card";
import { Link } from "@/i18n/navigation";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { safeWebUrl } from "@/lib/links";
import { cn } from "@/lib/utils";
import type { MemberSheet } from "./api";
import { TrainingStatusBadge, VolunteeringStatusBadge, useDay, useMonth } from "./engagement-parts";
import { GoalRow } from "./objectives-page";
import { useLeads, useMemberSheet } from "./queries";

/** Team Manager – ERP Requirements §2: all a member's season on one page, for them, their heads, the TM and the Bureau. */
export function MemberSheetView() {
  const t = useTranslations("Engagement");
  const tErrors = useTranslations("Errors");
  const { id } = useParams<{ id: string }>();
  const me = useMe();
  const leads = useLeads();
  const sheet = useMemberSheet(Number(id));
  const adding = useMemberAdding();
  // A department head edits their own members: the API says whether this one is theirs.
  const manage = useMemberManage(adding.data?.can_add && !adding.data.can_manage ? Number(id) : 0);
  const tDirectory = useTranslations("Directory");
  const back = me.data && String(me.data.id) === id ? "/profile" : leads ? "/engagement/team" : "/";

  return (
    <PageShell>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <BackLink href={back}>
          {t(back === "/profile" ? "backProfile" : back === "/" ? "backHome" : "backTeam")}
        </BackLink>
        {/* The Board and the Team Manager edit the members (decision D-025); a head, those of their department. */}
        {adding.data?.can_manage || manage.data ? (
          <Link href={`/members/${id}/edit`} className={buttonClassName("secondary", "sm")}>
            <Pencil className="size-4" aria-hidden="true" />
            {tDirectory("editMember")}
          </Link>
        ) : null}
      </div>
      {sheet.isError ? (
        <Alert tone="error">{errorText(sheet.error, tErrors)}</Alert>
      ) : !sheet.data ? (
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      ) : (
        <SheetContent sheet={sheet.data} />
      )}
    </PageShell>
  );
}

const listClass = "divide-y divide-line";
const rowClass = "flex flex-wrap items-center gap-x-3 gap-y-1.5 py-2.5 text-sm last:pb-0";

function SheetContent({ sheet }: { sheet: MemberSheet }) {
  const unitLivery = useUnitLivery();
  const t = useTranslations("Engagement");
  const tMeetings = useTranslations("Meetings");
  const tRanking = useTranslations("Ranking");
  const tDiscipline = useTranslations("Discipline");
  const tDirectory = useTranslations("Directory");
  const format = useFormatter();
  const day = useDay();
  const month = useMonth();
  const score = useScore();
  const { member } = sheet;
  const memberships = currentMemberships(member.memberships, clubToday(new Date()));
  const primary = memberships.find((membership) => membership.is_primary) ?? memberships[0];
  const colours = unitLivery(primary?.org_unit.code);
  const percent = (value: number | null) =>
    value == null ? "—" : `${format.number(value, { maximumFractionDigits: 0, numberingSystem: "latn" })} %`;
  const dateTime = (value: string) =>
    format.dateTime(new Date(value), { dateStyle: "medium", numberingSystem: "latn" });

  return (
    <>
      <MemberHero member={member} colours={colours} car={colours.car} membership={primary}>
        <p className="mt-2 text-sm text-steel">
          {colours.team}
          {member.race_number ? ` · ${t("raceNumber", { number: String(member.race_number) })}` : null}
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <StatusBadge status={member.status} />
          {sheet.health.status ? <MemberHealthBadge status={sheet.health.status} /> : null}
        </div>
      </MemberHero>

      <dl className="grid gap-x-6 gap-y-4 rounded-lg border border-line bg-surface p-4 shadow-card sm:grid-cols-2 sm:p-5 xl:grid-cols-4">
        <Fact label={t("studies")}>
          {member.study_level ? t(`studyLevel.${member.study_level}`) : t("studyUnknown")}
          {member.study_field ? (
            <>
              {" · "}
              <bdi>{member.study_field}</bdi>
            </>
          ) : null}
        </Fact>
        <Fact label={t("currentUnits")}>
          {memberships.length > 0
            ? memberships.map((membership) => (
                <span key={membership.id} className="block">
                  <bdi>{`${membership.org_unit.name} (${membership.role.name})`}</bdi>
                </span>
              ))
            : "—"}
        </Fact>
        {/* The projects under way or planned they work on or manage (decision D-025). */}
        <Fact label={t("currentProjects")}>
          {member.projects.length > 0
            ? member.projects.map((project) => (
                <span key={project.id} className="block">
                  <Link href={`/projects/${project.id}`} className="text-navy hover:text-racing">
                    <bdi>{project.name}</bdi>
                  </Link>
                  {project.manages ? ` (${tDirectory("projectManager")})` : null}
                </span>
              ))
            : "—"}
        </Fact>
        <Fact label={t("activity")}>
          {sheet.health.last_activity
            ? t("lastActivity", { date: dateTime(sheet.health.last_activity) })
            : t("noActivity")}
        </Fact>
      </dl>

      {member.alumni_profile ? <AlumniCard profile={member.alumni_profile} colour={colours.color} /> : null}

      <Card title={t("sheetGoalsTitle", { season: `${sheet.season}-${sheet.season + 1}` })}>
        {sheet.objectives.length === 0 ? (
          <p className="text-sm text-muted">{t("noGoals")}</p>
        ) : (
          <ul className="space-y-3">
            {sheet.objectives.map((goal) => (
              <GoalRow key={goal.id} goal={goal} />
            ))}
          </ul>
        )}
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title={t("sheetDeliverablesTitle")}>
          <Figures
            items={[
              [t("openDeliverables"), String(sheet.deliverables.open)],
              [t("overdueDeliverables"), String(sheet.deliverables.overdue), sheet.deliverables.overdue > 0],
              [t("validatedDeliverables"), String(sheet.deliverables.validated_recently)],
            ]}
          />
          {sheet.deliverables.current.length > 0 ? (
            <ul className={cn(listClass, "mt-4 border-t border-line")}>
              {sheet.deliverables.current.map((item) => (
                <li key={item.id} className={rowClass}>
                  <Link
                    href={`/work/deliverables/${item.id}`}
                    dir="auto"
                    className="min-w-0 flex-1 basis-28 font-semibold break-words text-navy hover:text-racing rtl:text-right"
                  >
                    {item.title}
                  </Link>
                  <DeliverableStatusBadge status={item.status} />
                  {item.overdue ? (
                    <Badge tone="danger">
                      <AlertTriangle className="size-3" aria-hidden="true" />
                      {t("late")}
                    </Badge>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
        </Card>

        <Card title={t("sheetPresenceTitle")}>
          <Figures
            items={[
              [t("presenceMonth"), percent(sheet.presence.month)],
              [t("presenceSeason"), percent(sheet.presence.season)],
            ]}
          />
          {sheet.presence.recent.length > 0 ? (
            <ul className={cn(listClass, "mt-4 border-t border-line")}>
              {sheet.presence.recent.map((session) => (
                <li key={session.id} className={rowClass}>
                  <CalendarDays className="size-4 shrink-0 text-muted" aria-hidden="true" />
                  <Link
                    href={`/meetings/${session.id}`}
                    dir="auto"
                    className="min-w-0 flex-1 basis-28 font-semibold break-words text-navy hover:text-racing rtl:text-right"
                  >
                    {session.title}
                  </Link>
                  <span className="text-xs text-muted">{dateTime(session.starts_at)}</span>
                  <Badge
                    tone={session.status === "absent" ? "danger" : session.status === "late" ? "warning" : "success"}
                  >
                    {tMeetings(`attendance.${session.status}`)}
                  </Badge>
                </li>
              ))}
            </ul>
          ) : null}
        </Card>

        {sheet.contributions ? (
          <Card title={t("sheetContributionsTitle")}>
            <Figures items={[[t("seasonPoints"), String(sheet.contributions.season_points)]]} />
            {sheet.contributions.scores.length > 0 ? (
              <ul className={cn(listClass, "mt-4 border-t border-line")}>
                {sheet.contributions.scores.map((row) => (
                  <li key={row.month} className={rowClass}>
                    <span className="min-w-0 flex-1 text-ink">{month(row.month)}</span>
                    <span className="text-muted">{t("scoreValue", { value: score(row.final) })}</span>
                    {row.category ? <Badge tone="info">{tRanking(`categoryName.${row.category}`)}</Badge> : null}
                    {row.rank != null ? (
                      <span className="text-xs text-muted">{t("rank", { rank: row.rank })}</span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-4 text-sm text-muted">{t("noScores")}</p>
            )}
          </Card>
        ) : null}

        <Card title={t("sheetWarningsTitle")}>
          {sheet.warnings.length === 0 ? (
            <p className="text-sm text-muted">{t("noWarnings")}</p>
          ) : (
            <ul className={cn(listClass, "[&>li:first-child]:pt-0")}>
              {sheet.warnings.map((warning) => (
                <li key={warning.id} className={rowClass}>
                  <ShieldAlert className="size-4 shrink-0 text-racing" aria-hidden="true" />
                  <Link
                    href={`/discipline/warnings/${warning.id}`}
                    className="font-semibold text-navy hover:text-racing"
                  >
                    {t("warningNumber", { level: warning.level })}
                  </Link>
                  <Badge tone="neutral">{tDiscipline(`ground.${warning.ground}`)}</Badge>
                  <span className="text-xs text-muted">{dateTime(warning.issued_at)}</span>
                  {warning.status === "cancelled" ? <Badge>{t("cancelledWarning")}</Badge> : null}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title={t("sheetTrainingsTitle")}>
          {sheet.trainings.length === 0 ? (
            <p className="text-sm text-muted">{t("noTrainings")}</p>
          ) : (
            <ul className={cn(listClass, "[&>li:first-child]:pt-0")}>
              {sheet.trainings.map((training) => (
                <li key={training.id} className={rowClass}>
                  <GraduationCap className="size-4 shrink-0 text-muted" aria-hidden="true" />
                  <span dir="auto" className="min-w-0 flex-1 basis-28 font-medium break-words text-ink rtl:text-right">
                    {training.topic}
                  </span>
                  <TrainingStatusBadge status={training.status} />
                  {training.followed_on ? (
                    <span className="text-xs text-muted">{day(training.followed_on)}</span>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title={t("sheetVolunteeringTitle")}>
          {sheet.volunteering.months_covered.length > 0 ? (
            <p className="mb-3 text-sm text-ink">
              {t("monthsCovered", { months: sheet.volunteering.months_covered.map(month).join(", ") })}
            </p>
          ) : null}
          {sheet.volunteering.activities.length === 0 ? (
            <p className="text-sm text-muted">{t("noActivities")}</p>
          ) : (
            <ul className={cn(listClass, "[&>li:first-child]:pt-0")}>
              {sheet.volunteering.activities.map((activity) => (
                <li key={activity.id} className={rowClass}>
                  <HandHeart className="size-4 shrink-0 text-muted" aria-hidden="true" />
                  <span dir="auto" className="min-w-0 flex-1 basis-28 font-medium break-words text-ink rtl:text-right">
                    {activity.title}
                  </span>
                  <span className="text-xs text-muted">{day(activity.date)}</span>
                  <VolunteeringStatusBadge status={activity.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}

/** The Figma's alumni card: where a former member works now, and whether they mentor the team. */
function AlumniCard({
  profile,
  colour,
}: {
  profile: NonNullable<MemberSheet["member"]["alumni_profile"]>;
  colour: string;
}) {
  const t = useTranslations("Engagement");
  const linkedin = safeWebUrl(profile.linkedin_url);
  const items: [string, ReactNode][] = [
    [t("alumniYear"), profile.graduation_year ?? "—"],
    [t("alumniCompany"), profile.current_company ? <bdi>{profile.current_company}</bdi> : "—"],
    [t("alumniPosition"), profile.current_position ? <bdi>{profile.current_position}</bdi> : "—"],
    [
      t("alumniMentor"),
      <Badge key="mentor" tone={profile.willing_to_mentor ? "success" : "neutral"}>
        {t(profile.willing_to_mentor ? "alumniMentorYes" : "alumniMentorNo")}
      </Badge>,
    ],
  ];
  return (
    <section
      aria-labelledby="alumni-title"
      className="rounded-lg border border-s-4 border-line bg-surface p-4 shadow-card sm:p-5"
      style={{ borderInlineStartColor: colour }}
    >
      <h2
        id="alumni-title"
        className="heading mb-4 flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy"
      >
        <Briefcase className="size-4 text-muted" aria-hidden="true" />
        {t("alumniTitle")}
      </h2>
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {items.map(([label, value]) => (
          <Fact key={label} label={label}>
            {value}
          </Fact>
        ))}
      </dl>
      {linkedin ? (
        <a
          href={linkedin}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-navy transition-colors hover:text-racing"
        >
          <Link2 className="size-3.5" aria-hidden="true" />
          {t("alumniLinkedin")}
        </a>
      ) : null}
    </section>
  );
}

/** A few figures side by side: a label above a large number, in red for what is late. */
function Figures({ items }: { items: [label: string, value: ReactNode, late?: boolean][] }) {
  return (
    <dl className="flex flex-wrap gap-x-8 gap-y-3">
      {items.map(([label, value, late]) => (
        <div key={label} className="space-y-1">
          <dt className="text-xs text-muted">{label}</dt>
          <dd
            className={cn(
              "font-display text-3xl leading-none font-bold tabular-nums",
              late ? "text-racing" : "text-navy",
            )}
          >
            {value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
