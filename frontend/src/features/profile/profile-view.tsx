"use client";

import { ClipboardList, Link2, Mail, Phone, Sparkles } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Avatar } from "@/components/ui/avatar";
import { CarStage } from "@/components/ui/car-stage";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LiveryLogo } from "@/components/ui/livery-logo";
import { PageShell } from "@/components/ui/page-shell";
import type { Me } from "@/features/auth/api";
import { useMe } from "@/features/auth/use-me";
import type { Membership } from "@/features/members/api";
import { MembershipBadges, StatusBadge } from "@/features/members/member-badges";
import { currentMemberships, pastMemberships } from "@/features/members/memberships";
import { useMemberLivery } from "@/features/members/use-member-livery";
import { DepartmentName } from "@/features/workflow/rows";
import { clubToday } from "@/lib/dates";
import { Link } from "@/i18n/navigation";
import { safeWebUrl, telHref } from "@/lib/links";
import { livery, mainMembership } from "@/lib/livery";
import { AlumniPreference } from "./alumni-preference";
import { LanguagePreference } from "./language-preference";
import { EmailPreference } from "./email-preference";
import { RaceNumberPreference } from "./race-number";
import { StudyPreference } from "./study-preference";
import { PresenceCard } from "@/features/meetings/presence-card";
import { buttonClassName } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function ProfileView() {
  const { data: member } = useMe();
  return (
    <PageShell>
      <ProfileHero member={member ?? undefined} />
      {member ? (
        <ProfileContent member={member} />
      ) : (
        <Card>
          <LinesPlaceholder lines={3} />
        </Card>
      )}
    </PageShell>
  );
}

/** Who I am, beside my department's car. Until the member and their department are known: no car, never another's. */
function ProfileHero({ member }: { member: Me | undefined }) {
  const t = useTranslations("Profile");
  const format = useFormatter();
  const mine = useMemberLivery();
  const colours = mine?.colours ?? livery("team");
  // "Today" is only asked for in the browser, once the member is known: never frozen at build time.
  const main = member ? mainMembership(member.memberships, clubToday(new Date())) : undefined;
  return (
    <CarStage
      livery={{ color: colours.color, shade: colours.shade, car: mine?.car.car ?? null }}
      size="hero"
      className="flex min-h-68 flex-col justify-center p-5 sm:p-8"
    >
      <h1 className="heading text-lg leading-tight font-bold tracking-wide text-steel">{t("title")}</h1>
      {member ? (
        <div className="mt-4 flex flex-wrap items-start gap-x-6 gap-y-4 md:max-w-[52%]">
          <span className="rounded-full border-3 p-1" style={{ borderColor: colours.color }}>
            <Avatar
              firstName={member.first_name}
              lastName={member.last_name}
              seed={member.id}
              className="size-16 text-xl sm:size-24 sm:text-3xl"
            />
          </span>
          <div className="min-w-0 flex-1 basis-56">
            <h2 className="heading text-4xl leading-none font-extrabold break-words sm:text-5xl sm:leading-none rtl:leading-tight">
              <bdi>
                {member.first_name} {member.last_name}
              </bdi>
            </h2>
            {main ? (
              <p className="mt-3 flex items-center gap-2.5 text-sm font-semibold text-white/90">
                <LiveryLogo livery={colours} className="size-8" />
                <bdi>{`${main.role.name} · ${main.org_unit.name}`}</bdi>
              </p>
            ) : null}
            <p className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-steel">
              <StatusBadge status={member.status} />
              {member.join_date ? (
                <span>
                  {t("joined", {
                    date: format.dateTime(new Date(member.join_date), { dateStyle: "long", numberingSystem: "latn" }),
                  })}
                </span>
              ) : null}
            </p>
            <Link href={`/members/${member.id}`} className={cn(buttonClassName("secondary"), "mt-5")}>
              <ClipboardList className="size-4" aria-hidden="true" />
              {t("fullSheet")}
            </Link>
          </div>
        </div>
      ) : (
        <div className="mt-4 h-24 w-80 max-w-full animate-pulse rounded bg-white/10" aria-hidden="true" />
      )}
    </CarStage>
  );
}

// Drawn only in the browser, once the API has answered: "today" is never frozen at build time.
function ProfileContent({ member }: { member: Me }) {
  const t = useTranslations("Profile");
  const format = useFormatter();
  const today = clubToday(new Date());
  const current = currentMemberships(member.memberships, today);
  const past = pastMemberships(member.memberships, today);
  const phone = telHref(member.phone);
  const facebook = safeWebUrl(member.facebook_url);
  // Latin digits, as written in Algeria, also on Arabic pages.
  const date = (value: string) => format.dateTime(new Date(value), { dateStyle: "long", numberingSystem: "latn" });

  return (
    <div className="grid items-start gap-5 lg:grid-cols-2">
      <div className="min-w-0 space-y-5">
        <Card flush title={t("contactTitle")}>
          <dl className="divide-y divide-line text-sm">
            <Detail icon={<Mail />} label={t("email")}>
              <a
                href={`mailto:${member.email}`}
                className="text-navy underline-offset-2 hover:text-racing hover:underline"
              >
                <bdi className="[overflow-wrap:anywhere]">{member.email}</bdi>
              </a>
            </Detail>
            <Detail icon={<Phone />} label={t("phone")}>
              {phone ? (
                <a href={phone} dir="ltr" className="text-navy underline-offset-2 hover:text-racing hover:underline">
                  {member.phone}
                </a>
              ) : (
                <NotProvided />
              )}
            </Detail>
            <Detail icon={<Link2 />} label={t("facebook")}>
              {facebook ? (
                <a
                  href={facebook}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-navy underline-offset-2 hover:text-racing hover:underline"
                >
                  {t("facebookOpen")}
                </a>
              ) : (
                <NotProvided />
              )}
            </Detail>
            <Detail icon={<Sparkles />} label={t("skills")}>
              {member.skill ? <span className="whitespace-pre-line">{member.skill}</span> : <NotProvided />}
            </Detail>
          </dl>
          <p className="border-t border-line px-4 py-3 text-sm text-muted sm:px-5">{t("contactNote")}</p>
        </Card>
        <Card flush title={t("membershipsTitle")}>
          {current.length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noMemberships")}</p>
          ) : (
            <MembershipList memberships={current} date={date} />
          )}
          {past.length > 0 ? (
            <>
              <h3 className="border-y border-line bg-canvas px-4 py-2 text-xs font-semibold text-muted sm:px-5">
                {t("pastMemberships")}
              </h3>
              <MembershipList memberships={past} date={date} />
            </>
          ) : null}
        </Card>
        {member.status === "alumni" ? (
          <Card title={t("alumniTitle")} description={t("alumniNote")}>
            <AlumniPreference member={member} />
          </Card>
        ) : null}
        <Card title={t("studyTitle")} description={t("studyNote")}>
          <StudyPreference member={member} />
        </Card>
        <Card title={t("languageTitle")} description={t("languageNote")}>
          <LanguagePreference current={member.language ?? ""} />
        </Card>
      </div>
      <div className="min-w-0 space-y-5">
        <PresenceCard />
        <Card title={t("raceTitle")} description={t("raceNote")}>
          <RaceNumberPreference member={member} />
        </Card>
        <Card flush title={t("emailsTitle")} description={t("emailsNote")}>
          <EmailPreference member={member} />
        </Card>
      </div>
    </div>
  );
}

function MembershipList({ memberships, date }: { memberships: Membership[]; date: (value: string) => string }) {
  const t = useTranslations("Profile");
  return (
    <ul className="divide-y divide-line">
      {memberships.map((membership) => (
        <li
          key={membership.id}
          className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 sm:px-5"
        >
          {/* Unit and role names are data, shown as saved in the ERP. */}
          <div className="min-w-0 text-sm">
            <p className="font-semibold text-ink">
              <DepartmentName id={membership.org_unit.id} name={membership.org_unit.name} />
            </p>
            <p className="mt-0.5 text-muted">
              {membership.role.name}
              {membership.start_date ? (
                <>
                  {" · "}
                  {membership.end_date
                    ? t("period", { start: date(membership.start_date), end: date(membership.end_date) })
                    : t("since", { date: date(membership.start_date) })}
                </>
              ) : null}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <MembershipBadges membership={membership} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function Detail({ icon, label, children }: { icon: ReactNode; label: string; children: ReactNode }) {
  return (
    <div className="flex items-center gap-4 px-4 py-3 sm:px-5">
      <span
        className="grid size-10 shrink-0 place-items-center rounded-md bg-info-soft text-navy [&>svg]:size-5"
        aria-hidden="true"
      >
        {icon}
      </span>
      <div className="min-w-0 space-y-0.5">
        <dt className="text-xs text-muted">{label}</dt>
        <dd className="font-medium text-ink">{children}</dd>
      </div>
    </div>
  );
}

function NotProvided() {
  const t = useTranslations("Profile");
  return <span className="font-normal text-muted">{t("notProvided")}</span>;
}
