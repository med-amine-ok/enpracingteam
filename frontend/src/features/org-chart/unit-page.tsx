"use client";

import { ChevronRight, Pencil } from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CarStage } from "@/components/ui/car-stage";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LiveryLogo } from "@/components/ui/livery-logo";
import { LoadError } from "@/components/ui/load-error";
import { PageShell } from "@/components/ui/page-shell";
import { ProgressBar } from "@/components/ui/progress-bar";
import { UnitMark } from "@/components/ui/unit-mark";
import { useMe } from "@/features/auth/use-me";
import { useFollowedMembers, useLeads } from "@/features/engagement/queries";
import type { Member, OrgUnit } from "@/features/members/api";
import { useMembers, useOrgUnits, useUnitLivery } from "@/features/members/use-members";
import { progressOf } from "@/features/projects/project-roadmap";
import type { Project } from "@/features/work/api";
import { ProjectHealthBadge } from "@/features/work/badges";
import { useProjects } from "@/features/work/queries";
import { Link } from "@/i18n/navigation";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { OrgUnitForm } from "./org-unit-form";
import { ProjectDepartmentView } from "./project-department-view";
import { buildOrgChart, type UnitNode, type UnitPerson } from "./tree";

function find(nodes: UnitNode[], id: number): UnitNode | null {
  for (const node of nodes) {
    if (node.unit.id === id) {
      return node;
    }
    const below = find(node.children, id);
    if (below) {
      return below;
    }
  }
  return null;
}

function unitIds(node: UnitNode): number[] {
  return [node.unit.id, ...node.children.flatMap(unitIds)];
}

/** A department's page, as in the team's Figma (decision D-022): its livery, what it does, its heads, its members
 * (main, then junior), its projects and the units below it. */
export function UnitPage() {
  const t = useTranslations("OrgChart");
  const tErrors = useTranslations("Errors");
  const { id } = useParams<{ id: string }>();
  const me = useMe();
  const units = useOrgUnits();
  const members = useMembers();
  const projects = useProjects();
  const error = units.error ?? members.error;

  if (error) {
    return (
      <PageShell>
        <Alert tone="error">{errorText(error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!units.data || !members.data) {
    return (
      <PageShell>
        <div className="h-64 animate-pulse rounded-lg bg-navy" aria-hidden="true" />
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      </PageShell>
    );
  }
  // Drawn once the data is in, in the browser: "today" is never frozen at build time.
  const node = find(buildOrgChart(units.data, members.data, clubToday(new Date())), Number(id));
  if (!node) {
    return (
      <PageShell>
        <BackLink href="/org-chart">{t("title")}</BackLink>
        <Alert tone="error">{t("unitNotFound")}</Alert>
      </PageShell>
    );
  }
  const caps = me.data?.capabilities;
  const isClubAdmin = Boolean(caps?.is_club_admin);
  const techTeamIds = caps?.technical_team_admin_org_ids ?? [];
  const canEdit =
    isClubAdmin ||
    (node.unit.type === "technical_department" && node.unit.parent != null && techTeamIds.includes(node.unit.parent));
  const ids = new Set(unitIds(node));
  return (
    <UnitContent
      node={node}
      allUnits={units.data}
      allMembers={members.data}
      canEdit={canEdit}
      isClubAdmin={isClubAdmin}
      technicalTeamIds={techTeamIds}
      projects={projects.data?.filter((project) => ids.has(project.org_unit.id))}
      projectsError={projects.error}
    />
  );
}

function UnitContent({
  node,
  allUnits,
  allMembers,
  canEdit,
  isClubAdmin,
  technicalTeamIds,
  projects,
  projectsError,
}: {
  node: UnitNode;
  allUnits: OrgUnit[];
  allMembers: Member[];
  canEdit: boolean;
  isClubAdmin: boolean;
  technicalTeamIds: number[];
  projects: Project[] | undefined;
  projectsError: Error | null;
}) {
  const t = useTranslations("OrgChart");
  const unitLivery = useUnitLivery();
  const me = useMe();
  const leads = useLeads();
  const followed = useFollowedMembers(leads && !isClubAdmin);
  const followedIds = new Set((followed.data ?? []).map((m) => m.id));
  const canOpenSheet = (memberId: number) => isClubAdmin || me.data?.id === memberId || followedIds.has(memberId);
  const [editing, setEditing] = useState(false);
  const colours = unitLivery(node.unit.code);
  const isProjectDept = node.unit.code === "dept-projet";
  const isTechnicalTeam = node.unit.type === "technical_team";
  // Every distinct individual in this unit and all descendant units without exception.
  const people = node.allPeople;
  const heads = node.people.filter((person) => person.membership.role.is_leadership);
  const rest = people.filter((person) => !heads.some((head) => head.member.id === person.member.id));
  const groups = [
    { key: "main", people: rest.filter((person) => person.membership.member_level === "main") },
    { key: "junior", people: rest.filter((person) => person.membership.member_level === "junior") },
    { key: "other", people: rest.filter((person) => !person.membership.member_level) },
  ] as const;

  // Beside the members: the unit's projects (a technical team shows them above, in detail) and the units below it.
  const hasAside = !isTechnicalTeam || node.children.length > 0;

  return (
    <PageShell>
      <div className="flex min-h-9 flex-wrap items-center justify-between gap-3">
        <BackLink href="/org-chart">{t("title")}</BackLink>
        {canEdit && !editing ? (
          <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
            <Pencil className="size-3.5" aria-hidden="true" />
            {t("admin.editUnit")}
          </Button>
        ) : null}
      </div>
      {editing && canEdit ? (
        <OrgUnitForm
          unit={node.unit}
          units={allUnits}
          members={allMembers}
          isClubAdmin={isClubAdmin}
          technicalTeamIds={technicalTeamIds}
          onDone={() => setEditing(false)}
        />
      ) : null}

      <CarStage livery={colours} size="hero" className="flex min-h-64 flex-col justify-center p-5 sm:p-8">
        <div className={colours.car ? "space-y-4 md:max-w-[50%]" : "max-w-3xl space-y-4"}>
          <p className="flex items-center gap-3 text-sm font-semibold text-white/90">
            <LiveryLogo livery={colours} />
            <span>{t("unitEyebrow", { type: t(`types.${node.unit.type}`), team: colours.team })}</span>
          </p>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <h1 className="heading min-w-0 text-3xl leading-none font-extrabold break-words sm:text-5xl sm:leading-none rtl:leading-tight sm:rtl:text-3xl sm:rtl:leading-tight">
              <bdi>{node.unit.name}</bdi>
            </h1>
            {node.unit.short_name ? <Badge>{node.unit.short_name}</Badge> : null}
          </div>
          {node.unit.description ? (
            <p dir="auto" className="text-sm leading-relaxed whitespace-pre-line text-white/90">
              {node.unit.description}
            </p>
          ) : null}
          <p className="flex items-baseline gap-2">
            <span className="font-display text-4xl leading-none font-bold tabular-nums">{node.total}</span>
            <span className="text-sm text-white/80">{t("membersShort", { count: node.total })}</span>
          </p>
        </div>
      </CarStage>

      {isProjectDept || isTechnicalTeam ? <ProjectDepartmentView unitId={node.unit.id} /> : null}

      {!isProjectDept ? (
        <>
          {heads.length > 0 ? (
            <Card title={t("headsTitle")}>
              <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {heads.map((person) => (
                  <li key={person.member.id}>
                    <PersonCard person={person} unitId={node.unit.id} open={canOpenSheet(person.member.id)} />
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}

          <div className={cn("grid items-start gap-5", hasAside && "lg:grid-cols-[minmax(0,1fr)_minmax(18rem,24rem)]")}>
            <Card title={t("membersTitle", { count: rest.length, shown: String(rest.length) })} className="@container">
              {rest.length === 0 ? (
                <p className="text-sm text-muted">{t("noMembers")}</p>
              ) : (
                <div className="space-y-6">
                  {groups
                    .filter((group) => group.people.length > 0)
                    .map((group) => (
                      <section key={group.key} aria-label={t(`level.${group.key}`)} className="space-y-2.5">
                        <h3 className="text-sm font-semibold text-muted">
                          {t(`level.${group.key}`)} · {group.people.length}
                        </h3>
                        <ul className="grid gap-2.5 @lg:grid-cols-2 @4xl:grid-cols-3">
                          {group.people.map((person) => (
                            <li key={person.member.id}>
                              <PersonCard person={person} unitId={node.unit.id} open={canOpenSheet(person.member.id)} />
                            </li>
                          ))}
                        </ul>
                      </section>
                    ))}
                </div>
              )}
            </Card>

            {hasAside ? (
              <div className="space-y-5">
                {!isTechnicalTeam ? (
                  <Card title={t("projectsTitle")} flush>
                    {projectsError ? (
                      <div className="p-4 sm:px-5">
                        <LoadError error={projectsError} />
                      </div>
                    ) : !projects ? (
                      <div className="p-4 sm:px-5">
                        <LinesPlaceholder lines={2} />
                      </div>
                    ) : projects.length === 0 ? (
                      <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noProjects")}</p>
                    ) : (
                      <ul className="divide-y divide-line">
                        {projects.map((project) => (
                          <li key={project.id}>
                            <ProjectLine project={project} />
                          </li>
                        ))}
                      </ul>
                    )}
                  </Card>
                ) : null}

                {node.children.length > 0 ? (
                  <Card title={t("subUnitsTitle")} flush>
                    <ul className="divide-y divide-line">
                      {node.children.map((child) => (
                        <li key={child.unit.id}>
                          <Link
                            href={`/org-chart/${child.unit.id}`}
                            className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-canvas sm:px-5"
                          >
                            <UnitMark
                              color={unitLivery(child.unit.code).color}
                              className="flex-1 text-sm font-semibold break-words text-navy"
                            >
                              {child.unit.name}
                            </UnitMark>
                            <span className="shrink-0 text-xs text-muted">
                              {t("total", { count: child.total, shown: String(child.total) })}
                            </span>
                            <ChevronRight className="size-4 shrink-0 text-muted rtl:rotate-180" aria-hidden="true" />
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </Card>
                ) : null}
              </div>
            ) : null}
          </div>
        </>
      ) : null}
    </PageShell>
  );
}

/** Someone of the unit, leading to their page for those who may open it. */
function PersonCard({
  person: { member, membership },
  unitId,
  open,
}: {
  person: UnitPerson;
  unitId: number;
  open: boolean;
}) {
  const className = "flex h-full items-center gap-3 rounded-md border border-line px-3 py-2.5";
  const content = (
    <>
      <Avatar firstName={member.first_name} lastName={member.last_name} seed={member.id} />
      <span className="min-w-0 leading-tight break-words">
        <bdi className="block text-sm font-semibold text-navy rtl:text-right">
          {member.first_name} {member.last_name}
        </bdi>
        <span className="mt-0.5 block text-xs text-muted">
          <bdi>{membership.role.name}</bdi>
          {membership.org_unit.id !== unitId ? (
            <>
              {" · "}
              <bdi>{membership.org_unit.name}</bdi>
            </>
          ) : null}
        </span>
      </span>
    </>
  );
  return open ? (
    <Link
      href={`/members/${member.id}`}
      className={cn(className, "transition-colors hover:border-navy/40 hover:bg-canvas")}
    >
      {content}
    </Link>
  ) : (
    <div className={className}>{content}</div>
  );
}

function ProjectLine({ project }: { project: Project }) {
  const t = useTranslations("OrgChart");
  const progress = progressOf(project);
  return (
    <Link
      href={`/projects/${project.id}`}
      className="block space-y-2.5 px-4 py-3.5 transition-colors hover:bg-canvas sm:px-5"
    >
      <span className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1.5">
        <bdi className="min-w-0 flex-1 basis-40 text-sm leading-snug font-semibold break-words text-navy rtl:text-right">
          {project.name}
        </bdi>
        <ProjectHealthBadge health={project.health} />
      </span>
      <span className="flex items-center gap-3">
        <ProgressBar value={progress} label={t("projectProgress", { name: project.name })} className="block flex-1" />
        <span className="font-display text-sm font-bold text-navy tabular-nums" aria-hidden="true">
          {progress} %
        </span>
      </span>
    </Link>
  );
}
