"use client";

import {
  Briefcase,
  ClipboardList,
  FolderKanban,
  LayoutGrid,
  Link2,
  List,
  Mail,
  Phone,
  Search,
  UserPlus,
  UserRoundSearch,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useMemo, useState, type ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { CarStage } from "@/components/ui/car-stage";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { LiveryLogo } from "@/components/ui/livery-logo";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { UnitMark } from "@/components/ui/unit-mark";
import { useMe } from "@/features/auth/use-me";
import { useFollowedMembers, useLeads } from "@/features/engagement/queries";
import type { Member, MemberLevel, RoleType } from "@/features/members/api";
import { MembershipBadges, StatusBadge } from "@/features/members/member-badges";
import { currentMemberships } from "@/features/members/memberships";
import { deriveDirectoryOrgFilters, filterMembers, type StatusFilter } from "@/features/members/search";
import { DeleteMemberButton } from "./delete-member";
import {
  useDirectoryOrgFilters,
  useMemberAdding,
  useMembers,
  useOrgUnits,
  useUnitLivery,
} from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { safeWebUrl, telHref } from "@/lib/links";
import { cn } from "@/lib/utils";

const STATUSES: StatusFilter[] = ["active", "on_leave", "alumni", "all"];

/** Every member of the team, as the Figma's driver cards (or a list): search, filter by unit and status, contact. */
export function Directory() {
  const t = useTranslations("Directory");
  const tMember = useTranslations("Member");
  const tWorkflow = useTranslations("Workflow");
  const tErrors = useTranslations("Errors");
  const members = useMembers();
  const units = useOrgUnits();
  const directoryFilters = useDirectoryOrgFilters();
  const me = useMe();
  const followed = useFollowedMembers(useLeads());
  const adding = useMemberAdding();
  // The Board and the Team Manager delete members, never their own account.
  const canDelete = (id: number) => !!adding.data?.can_manage && id !== me.data?.id;
  // The full sheet: one's own, and those of the members one heads (everyone for the Team Manager and the Bureau).
  const sheets = useMemo(
    () => new Set([...(followed.data ?? []).map((member) => member.id), ...(me.data ? [me.data.id] : [])]),
    [followed.data, me.data],
  );
  const [query, setQuery] = useState("");
  const [selectedUnitId, setSelectedUnitId] = useState<number | null>(null);
  const [subUnitId, setSubUnitId] = useState<number | null>(null);
  const [roleType, setRoleType] = useState<RoleType | null>(null);
  const [memberLevel, setMemberLevel] = useState<MemberLevel | null>(null);
  const [status, setStatus] = useState<StatusFilter>("active");
  const [view, setView] = useState<"grid" | "list">("grid");
  // Typing stays fluid: the list follows a moment later.
  const deferredQuery = useDeferredValue(query);

  const orgFilters = useMemo(
    () => directoryFilters.data ?? (units.data ? deriveDirectoryOrgFilters(units.data, members.data) : null),
    [directoryFilters.data, units.data, members.data],
  );

  const primaryUnits = useMemo(
    () => (orgFilters ? [...orgFilters.club_departments, ...orgFilters.project_teams] : []),
    [orgFilters],
  );
  const effectivePrimaryId = selectedUnitId ?? orgFilters?.root?.id ?? null;
  const selectedPrimary = useMemo(
    () => primaryUnits.find((unit) => unit.id === effectivePrimaryId) ?? null,
    [primaryUnits, effectivePrimaryId],
  );
  const showSubUnitFilter = Boolean(selectedPrimary?.has_sub_unit_filter);
  const effectiveSubUnitId =
    showSubUnitFilter && subUnitId !== null && selectedPrimary?.sub_units.some((sub) => sub.id === subUnitId)
      ? subUnitId
      : null;
  const effectiveFilterUnitId = effectiveSubUnitId ?? effectivePrimaryId;

  const roleTypeOptions = useMemo(() => orgFilters?.role_types ?? [], [orgFilters]);
  const selectedRoleTypeOption = useMemo(
    () => (roleType ? (roleTypeOptions.find((opt) => opt.role_type === roleType) ?? null) : null),
    [roleTypeOptions, roleType],
  );
  const showLevelFilter = Boolean(selectedRoleTypeOption?.has_level_filter && selectedRoleTypeOption.levels.length > 0);
  const effectiveLevel =
    showLevelFilter &&
    memberLevel !== null &&
    selectedRoleTypeOption?.levels.some((opt) => opt.member_level === memberLevel)
      ? memberLevel
      : null;

  const results = useMemo(
    () =>
      members.data
        ? filterMembers(
            members.data,
            {
              query: deferredQuery,
              unitId: effectiveFilterUnitId,
              roleType,
              memberLevel: effectiveLevel,
              status,
            },
            clubToday(new Date()),
            units.data,
          )
        : [],
    [members.data, units.data, deferredQuery, effectiveFilterUnitId, roleType, effectiveLevel, status],
  );

  return (
    <PageShell>
      <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")}>
        {adding.data?.can_add ? (
          <Link href="/directory/new" className={buttonClassName("primary", "md")}>
            <UserPlus className="size-4" aria-hidden="true" />
            {t("addMember")}
          </Link>
        ) : null}
      </PageHeader>

      <FilterBar
        label={tWorkflow("filters")}
        active={
          Number(selectedPrimary !== null) +
          Number(effectiveSubUnitId !== null) +
          Number(roleType !== null) +
          Number(effectiveLevel !== null) +
          Number(status !== "active")
        }
        search={
          <TextField
            label={t("searchLabel")}
            type="search"
            icon={<Search />}
            placeholder={t("searchPlaceholder")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        }
      >
        <div className="md:w-56">
          <SelectField
            label={t("unitLabel")}
            value={effectivePrimaryId ?? ""}
            disabled={!orgFilters}
            onChange={(event) => {
              setSelectedUnitId(event.target.value ? Number(event.target.value) : null);
              setSubUnitId(null);
            }}
          >
            {orgFilters?.root ? <option value={orgFilters.root.id}>{orgFilters.root.name}</option> : null}
            {orgFilters && orgFilters.club_departments.length > 0 ? (
              <optgroup label={t("clubDepartmentsGroup")}>
                {orgFilters.club_departments.map((unit) => (
                  <option key={unit.id} value={unit.id}>
                    {unit.name}
                  </option>
                ))}
              </optgroup>
            ) : null}
            {orgFilters && orgFilters.project_teams.length > 0 ? (
              <optgroup label={t("projectTeamsGroup")}>
                {orgFilters.project_teams.map((unit) => (
                  <option key={unit.id} value={unit.id}>
                    {unit.name}
                  </option>
                ))}
              </optgroup>
            ) : null}
          </SelectField>
        </div>

        {showSubUnitFilter && selectedPrimary ? (
          <div className="md:w-52">
            <SelectField
              label={t("subUnitLabel")}
              value={effectiveSubUnitId ?? ""}
              disabled={selectedPrimary.sub_units.length === 0}
              onChange={(event) => setSubUnitId(event.target.value ? Number(event.target.value) : null)}
            >
              <option value="">
                {selectedPrimary.sub_units.length > 0
                  ? t("allSubUnits", { unit: selectedPrimary.name })
                  : t("noSubUnits", { unit: selectedPrimary.name })}
              </option>
              {selectedPrimary.sub_units.map((sub) => (
                <option key={sub.id} value={sub.id}>
                  {sub.name}
                </option>
              ))}
            </SelectField>
          </div>
        ) : null}

        <div className="md:w-48">
          <SelectField
            label={t("roleTypeLabel")}
            value={roleType ?? ""}
            disabled={roleTypeOptions.length === 0}
            onChange={(event) => {
              setRoleType(event.target.value ? (event.target.value as RoleType) : null);
              setMemberLevel(null);
            }}
          >
            <option value="">{t("allRoleTypes")}</option>
            {roleTypeOptions.map((option) => (
              <option key={option.role_type} value={option.role_type}>
                {tMember.has(`roleTypes.${option.role_type}`) ? tMember(`roleTypes.${option.role_type}`) : option.label}
              </option>
            ))}
          </SelectField>
        </div>

        {showLevelFilter && selectedRoleTypeOption ? (
          <div className="md:w-40">
            <SelectField
              label={t("levelLabel")}
              value={effectiveLevel ?? ""}
              onChange={(event) => setMemberLevel(event.target.value ? (event.target.value as MemberLevel) : null)}
            >
              <option value="">{t("allLevels")}</option>
              {selectedRoleTypeOption.levels.map((option) => (
                <option key={option.member_level} value={option.member_level}>
                  {tMember.has(`levels.${option.member_level}`)
                    ? tMember(`levels.${option.member_level}`)
                    : option.label}
                </option>
              ))}
            </SelectField>
          </div>
        ) : null}

        <div className="md:w-40">
          <SelectField
            label={t("statusLabel")}
            value={status}
            onChange={(event) => setStatus(event.target.value as StatusFilter)}
          >
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {value === "all" ? t("allStatuses") : tMember(`statuses.${value}`)}
              </option>
            ))}
          </SelectField>
        </div>
      </FilterBar>

      {members.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(members.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => members.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !members.data ? (
        <CardsPlaceholder />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p role="status" className="eyebrow">
              {t("count", { count: results.length, shown: String(results.length) })}
            </p>
            <Segmented
              label={t("view")}
              value={view}
              onChange={setView}
              options={[
                { value: "grid", label: t("viewGrid"), icon: <LayoutGrid /> },
                { value: "list", label: t("viewList"), icon: <List /> },
              ]}
            />
          </div>
          {results.length === 0 ? (
            <EmptyState icon={<UserRoundSearch />} title={t("emptyTitle")} text={t("emptyHint")} />
          ) : view === "grid" ? (
            <ul className="grid gap-3 sm:grid-cols-2 sm:gap-5 xl:grid-cols-3">
              {results.map((member) => (
                <DriverCard
                  key={member.id}
                  member={member}
                  sheet={sheets.has(member.id)}
                  deletable={canDelete(member.id)}
                />
              ))}
            </ul>
          ) : (
            <MemberTable members={results} sheets={sheets} canDelete={canDelete} />
          )}
        </>
      )}
    </PageShell>
  );
}

/**
 * A member as the Figma's driver card: the car of their department with their number, then their name, role and
 * how to reach them. From tablets, the name is written on the car's garage, above the car and never over it. On a
 * phone, the card is a row: the garage is a small tile and the name stands beside it.
 */
function DriverCard({ member, sheet, deletable }: { member: Member; sheet: boolean; deletable: boolean }) {
  const unitLivery = useUnitLivery();
  const t = useTranslations("Directory");
  const [primary, ...others] = currentMemberships(member.memberships, clubToday(new Date()));
  const colours = unitLivery(primary?.org_unit.code);
  const name = `${member.first_name} ${member.last_name}`;
  const skills = member.skill
    ? member.skill
        .split(/[,;\n]/)
        .map((skill) => skill.trim())
        .filter(Boolean)
        .slice(0, 2)
    : [];
  const heading = (
    <>
      <span className="font-display font-semibold sm:block sm:text-lg sm:leading-tight">{member.first_name}</span>{" "}
      <span className="heading font-extrabold [overflow-wrap:anywhere] sm:block sm:text-3xl sm:leading-none sm:rtl:text-2xl sm:rtl:leading-tight">
        {member.last_name}
      </span>
    </>
  );

  return (
    <li className="group grid grid-cols-[7.5rem_minmax(0,1fr)] grid-rows-[auto_1fr] overflow-hidden rounded-lg border border-line bg-surface shadow-card transition-all duration-300 hover:shadow-card-hover sm:grid-cols-1 sm:hover:-translate-y-1">
      <CarStage
        livery={colours}
        className="row-span-2 sm:col-start-1 sm:row-span-1 sm:row-start-1 sm:min-h-44"
        carClassName="max-sm:inset-x-1.5 max-sm:bottom-4 max-sm:w-auto"
      >
        <LiveryLogo livery={colours} className="absolute end-2.5 top-2.5 size-8 sm:end-4 sm:top-4 sm:size-10" />
        {member.race_number ? (
          <p className="heading absolute start-3 top-3 text-3xl leading-none font-extrabold tabular-nums sm:start-4 sm:top-auto sm:bottom-4 sm:text-5xl sm:leading-none">
            <span className="sr-only">{t("raceNumber")} </span>
            {member.race_number}
          </p>
        ) : null}
        {sheet ? (
          // The whole garage opens the member's page (the name is the link for keyboards and screen readers).
          <Link href={`/members/${member.id}`} aria-hidden="true" tabIndex={-1} className="absolute inset-0" />
        ) : null}
      </CarStage>
      <div className="pointer-events-none z-10 min-w-0 px-3 pt-3 sm:col-start-1 sm:row-start-1 sm:p-4 sm:pe-16 sm:pb-20 sm:text-white">
        <h2 className="text-lg leading-snug break-words text-navy sm:text-white">
          {sheet ? (
            <Link
              href={`/members/${member.id}`}
              className="pointer-events-auto rounded-sm underline-offset-4 hover:underline focus-visible:outline-current sm:inline-block"
            >
              {heading}
            </Link>
          ) : (
            heading
          )}
        </h2>
        <p className="text-xs font-semibold text-muted sm:mt-1 sm:text-sm sm:text-white/80">{colours.team}</p>
      </div>

      <div className="flex min-w-0 flex-col gap-2.5 px-3 pt-1.5 pb-3 sm:gap-3 sm:p-4 sm:pb-3">
        <div className="flex items-start justify-between gap-2 text-sm">
          {primary ? (
            <div className="min-w-0 break-words">
              <p className="font-semibold text-ink">
                <bdi>{primary.role.name}</bdi>
              </p>
              <p className="text-muted">
                <bdi>{primary.org_unit.name}</bdi>
              </p>
            </div>
          ) : (
            <p className="text-muted">{t("noUnit")}</p>
          )}
          {member.status && member.status !== "active" ? <StatusBadge status={member.status} /> : null}
        </div>
        {member.alumni_profile ? <AlumniLine profile={member.alumni_profile} /> : null}
        <div className="flex flex-wrap gap-1.5 empty:hidden">
          {primary ? (
            <>
              {/* "Primary membership" only helps beside other memberships. */}
              <MembershipBadges membership={others.length ? primary : { ...primary, is_primary: false }} />
              {others.map((membership) => (
                <Badge key={membership.id} className="max-w-full whitespace-normal">
                  {/* A position in the club (decision D-025): its role says it (President...); elsewhere, the unit. */}
                  <bdi>
                    {membership.org_unit.type === "governing_body" ? membership.role.name : membership.org_unit.name}
                  </bdi>
                </Badge>
              ))}
            </>
          ) : null}
          {skills.map((skill) => (
            <Badge key={skill} tone="info" className="max-w-full whitespace-normal">
              <bdi>{skill}</bdi>
            </Badge>
          ))}
        </div>
        {member.projects.length ? (
          <ul className="flex flex-wrap gap-x-4 gap-y-1" aria-label={t("projectsOf", { name })}>
            {member.projects.map((project) => (
              <li key={project.id} className="flex min-w-0 items-start gap-1.5 text-xs text-ink">
                <FolderKanban className="mt-px size-3.5 shrink-0 text-muted" aria-hidden="true" />
                <span className="min-w-0 break-words">
                  <bdi>{project.name}</bdi>
                  {project.manages ? <span className="ms-1 text-muted">· {t("projectManager")}</span> : null}
                </span>
              </li>
            ))}
          </ul>
        ) : null}
        <ContactLinks member={member} name={name} sheet={sheet} deletable={deletable} />
      </div>
    </li>
  );
}

function AlumniLine({ profile }: { profile: NonNullable<Member["alumni_profile"]> }) {
  const t = useTranslations("Directory");
  const work = [profile.current_position, profile.current_company].filter(Boolean).join(" · ");
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm text-ink">
      {work ? (
        <p className="flex min-w-0 items-center gap-1.5">
          <Briefcase className="size-3.5 shrink-0 text-muted" aria-hidden="true" />
          <bdi className="truncate">{work}</bdi>
        </p>
      ) : null}
      {profile.willing_to_mentor ? <Badge tone="success">{t("mentor")}</Badge> : null}
    </div>
  );
}

function ContactLinks({
  member,
  name,
  sheet,
  deletable,
}: {
  member: Member;
  name: string;
  sheet: boolean;
  deletable: boolean;
}) {
  const t = useTranslations("Directory");
  const phone = telHref(member.phone);
  const facebook = safeWebUrl(member.facebook_url);
  return (
    <div className="mt-auto flex flex-wrap items-center gap-2 border-line sm:border-t sm:pt-3">
      <ContactLink
        href={`mailto:${member.email}`}
        icon={<Mail />}
        label={t("emailMember", { name })}
        text={t("email")}
      />
      {phone ? <ContactLink href={phone} icon={<Phone />} label={t("callMember", { name })} text={t("call")} /> : null}
      {facebook ? (
        <ContactLink href={facebook} icon={<Link2 />} label={t("facebookMember", { name })} text="Facebook" external />
      ) : null}
      {sheet ? <SheetLink id={member.id} name={name} /> : null}
      {deletable ? <DeleteMemberButton memberId={member.id} name={name} /> : null}
    </div>
  );
}

/** The list view: one line per member, their department's colour before the unit. */
function MemberTable({
  members,
  sheets,
  canDelete,
}: {
  members: Member[];
  sheets: Set<number>;
  canDelete: (id: number) => boolean;
}) {
  const unitLivery = useUnitLivery();
  const t = useTranslations("Directory");
  const today = clubToday(new Date());
  const rows = members.map((member) => ({
    member,
    name: `${member.first_name} ${member.last_name}`,
    primary: currentMemberships(member.memberships, today).at(0),
  }));
  // Room for the three actions on one line, when there are three.
  const deletes = members.some((member) => canDelete(member.id));
  const columns: Column<(typeof rows)[number]>[] = [
    {
      key: "name",
      header: t("columnName"),
      cell: ({ member, name }) =>
        sheets.has(member.id) ? (
          <Link href={`/members/${member.id}`} className="font-semibold text-navy hover:text-racing">
            <bdi>{name}</bdi>
          </Link>
        ) : (
          <bdi className="font-semibold text-navy">{name}</bdi>
        ),
    },
    {
      key: "number",
      header: t("columnNumber"),
      numeric: true,
      cell: ({ member }) => member.race_number ?? "—",
    },
    {
      key: "role",
      header: t("columnRole"),
      cell: ({ primary }) => (primary ? <bdi>{primary.role.name}</bdi> : "—"),
    },
    {
      key: "unit",
      header: t("columnUnit"),
      cell: ({ primary }) =>
        primary ? (
          <UnitMark color={unitLivery(primary.org_unit.code).color}>{primary.org_unit.name}</UnitMark>
        ) : (
          <span className="text-muted">{t("noUnit")}</span>
        ),
    },
    {
      key: "status",
      header: t("columnStatus"),
      cell: ({ member }) => (member.status ? <StatusBadge status={member.status} /> : null),
    },
    {
      key: "actions",
      header: t("columnActions"),
      hiddenHeader: true,
      cell: ({ member, name }) => (
        <div className={cn("flex w-full flex-wrap items-center gap-2 @3xl:justify-end", deletes && "@3xl:min-w-64")}>
          <ContactLink
            href={`mailto:${member.email}`}
            icon={<Mail />}
            label={t("emailMember", { name })}
            text={t("email")}
          />
          {sheets.has(member.id) ? <SheetLink id={member.id} name={name} /> : null}
          {canDelete(member.id) ? <DeleteMemberButton memberId={member.id} name={name} /> : null}
        </div>
      ),
    },
  ];
  return <DataTable label={t("title")} columns={columns} rows={rows} rowKey={({ member }) => member.id} />;
}

// On a phone, the icon alone (its name is read out); a finger needs the room more than the word.
const actionClass =
  "inline-flex h-9 min-w-10 items-center justify-center gap-1.5 rounded-md border border-line px-2.5 text-2xs font-bold tracking-wider text-ink uppercase transition-colors hover:border-racing hover:text-racing sm:h-8 [&>svg]:size-4 sm:[&>svg]:size-3.5";

/** Opens the member's full sheet. */
function SheetLink({ id, name }: { id: number; name: string }) {
  const t = useTranslations("Directory");
  const label = t("sheetOf", { name });
  return (
    <Link href={`/members/${id}`} aria-label={label} title={label} className={actionClass}>
      <ClipboardList aria-hidden="true" />
      <span className="max-sm:hidden">{t("sheet")}</span>
    </Link>
  );
}

type ContactLinkProps = { href: string; icon: ReactNode; label: string; text: string; external?: boolean };

function ContactLink({ href, icon, label, text, external }: ContactLinkProps) {
  return (
    <a
      href={href}
      aria-label={label}
      title={label}
      {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
      className={actionClass}
    >
      {icon}
      <span className="max-sm:hidden">{text}</span>
    </a>
  );
}

function CardsPlaceholder() {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 sm:gap-5 xl:grid-cols-3" aria-hidden="true">
      {Array.from({ length: 6 }, (_, index) => (
        <li key={index} className="h-40 animate-pulse rounded-lg border border-line bg-surface sm:h-80" />
      ))}
    </ul>
  );
}
