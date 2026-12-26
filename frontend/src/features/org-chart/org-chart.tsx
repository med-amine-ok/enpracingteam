"use client";

import { Link } from "@/i18n/navigation";
import { ChevronDown, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useMemo, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CarStage } from "@/components/ui/car-stage";
import { LiveryLogo } from "@/components/ui/livery-logo";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { useMe } from "@/features/auth/use-me";
import { useMembers, useOrgUnits, useUnitLivery } from "@/features/members/use-members";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { OrgUnitForm } from "./org-unit-form";
import { buildOrgChart, type UnitNode, type UnitPerson } from "./tree";

/** The organisation of the team: every unit, its leaders and its members. */
export function OrgChart() {
  const t = useTranslations("OrgChart");
  const tErrors = useTranslations("Errors");
  const me = useMe();
  const members = useMembers();
  const units = useOrgUnits();
  const [creating, setCreating] = useState(false);
  const tree = useMemo(
    () => (members.data && units.data ? buildOrgChart(units.data, members.data, clubToday(new Date())) : null),
    [members.data, units.data],
  );
  const error = members.error ?? units.error;
  const caps = me.data?.capabilities;
  const canManageUnits = Boolean(caps?.can_manage_org_units);

  return (
    <PageShell>
      <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")}>
        {canManageUnits && units.data && members.data && !creating ? (
          <Button onClick={() => setCreating(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("admin.newUnit")}
          </Button>
        ) : null}
      </PageHeader>
      {creating && canManageUnits && units.data && members.data ? (
        <OrgUnitForm
          units={units.data}
          members={members.data}
          isClubAdmin={Boolean(caps?.is_club_admin)}
          technicalTeamIds={caps?.technical_team_admin_org_ids ?? []}
          onDone={() => setCreating(false)}
        />
      ) : null}
      {error ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(error, tErrors)}</Alert>
          <Button
            variant="secondary"
            onClick={() => {
              members.refetch();
              units.refetch();
            }}
          >
            {t("retry")}
          </Button>
        </div>
      ) : !tree ? (
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
          {Array.from({ length: 6 }, (_, index) => (
            <div key={index} className="h-60 animate-pulse rounded-lg border border-line bg-surface" />
          ))}
        </div>
      ) : (
        <>
          <Departments nodes={departmentsOf(tree)} />
          <ul className="space-y-4">
            {tree.map((node) => (
              <UnitBranch key={node.unit.id} node={node} depth={0} />
            ))}
          </ul>
        </>
      )}
    </PageShell>
  );
}

/** The club's departments, in the tree's order. */
function departmentsOf(nodes: UnitNode[]): UnitNode[] {
  return nodes.flatMap((node) => [
    ...(node.unit.type === "club_department" ? [node] : []),
    ...departmentsOf(node.children),
  ]);
}

/** The departments, each with its Formula 1 car in its garage, leading to its page. */
function Departments({ nodes }: { nodes: UnitNode[] }) {
  const unitLivery = useUnitLivery();
  const t = useTranslations("OrgChart");
  if (nodes.length === 0) {
    return null;
  }
  return (
    <section aria-labelledby="departments-title">
      <h2 id="departments-title" className="sr-only">
        {t("departmentsTitle")}
      </h2>
      <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 xl:gap-5">
        {nodes.map((node) => {
          const colours = unitLivery(node.unit.code);
          const leader = node.people.find((person) => person.membership.role.is_leadership);
          return (
            <li key={node.unit.id}>
              <Link
                href={`/org-chart/${node.unit.id}`}
                className="group grid h-full grid-cols-[7.5rem_minmax(0,1fr)] overflow-hidden rounded-lg border border-line bg-surface shadow-card transition-all duration-300 hover:shadow-card-hover sm:flex sm:flex-col sm:hover:-translate-y-1"
              >
                <CarStage
                  livery={colours}
                  className="min-h-24 p-2.5 sm:min-h-36 sm:p-4 xl:min-h-40"
                  carClassName="max-sm:inset-x-1.5 max-sm:bottom-4 max-sm:w-auto"
                >
                  <span className="flex items-center gap-3 text-sm font-semibold">
                    <LiveryLogo livery={colours} className="max-sm:size-8" />
                    <bdi className="max-sm:hidden">{colours.team}</bdi>
                  </span>
                </CarStage>
                <span className="flex min-w-0 flex-1 items-start justify-between gap-3 p-3 sm:gap-4 sm:p-4">
                  <span className="min-w-0">
                    <bdi className="block font-display text-base leading-snug font-bold tracking-wide break-words text-navy uppercase group-hover:text-racing sm:text-lg sm:leading-snug rtl:text-right">
                      {node.unit.name}
                    </bdi>
                    <bdi className="mt-0.5 block text-xs font-semibold text-muted sm:hidden rtl:text-right">
                      {colours.team}
                    </bdi>
                    {leader ? (
                      <bdi className="mt-0.5 block text-sm text-muted rtl:text-right">
                        {leader.member.first_name} {leader.member.last_name}
                      </bdi>
                    ) : null}
                  </span>
                  <span className="shrink-0 text-center">
                    <span className="block font-display text-2xl leading-none font-bold text-navy tabular-nums sm:text-3xl sm:leading-none">
                      {node.total}
                    </span>
                    <span className="mt-1 block text-xs text-muted">{t("membersShort", { count: node.total })}</span>
                  </span>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** A unit and those below it. The team itself is the card that holds them all. */
function UnitBranch({ node, depth }: { node: UnitNode; depth: number }) {
  const unitLivery = useUnitLivery();
  if (node.unit.type === "root") {
    return (
      <li id={`unit-${node.unit.id}`} className="scroll-mt-24 rounded-lg border border-line bg-surface shadow-card">
        <div className="border-b border-line px-4 py-3.5 sm:px-5">
          <UnitSummary node={node} depth={depth} />
        </div>
        {node.children.length > 0 ? (
          <div className="@container p-3 sm:p-5">
            <TeamUnits nodes={node.children} depth={depth + 1} />
          </div>
        ) : null}
      </li>
    );
  }
  return (
    <li id={`unit-${node.unit.id}`} className="min-w-0 scroll-mt-24">
      <div
        className="rounded-md border border-s-4 border-line bg-surface px-4 py-3 shadow-card"
        style={{ borderInlineStartColor: unitLivery(node.unit.code).color }}
      >
        <UnitSummary node={node} depth={depth} />
      </div>
      {node.children.length > 0 ? (
        <div className="@container ms-2 mt-3 border-s-2 border-line ps-3 sm:ms-4 sm:ps-4">
          {/* Two by two when none has a branch of its own: beside a longer branch, small ones would stand alone. */}
          <ul
            className={cn(
              "grid items-start gap-3",
              node.children.length > 1 &&
                node.children.every((child) => child.children.length === 0) &&
                "@md:grid-cols-2",
            )}
          >
            {node.children.map((child) => (
              <UnitBranch key={child.unit.id} node={child} depth={depth + 1} />
            ))}
          </ul>
        </div>
      ) : null}
    </li>
  );
}

/** What stands right under the team: its governing bodies across, then the units with a branch of their own beside
 * those without. */
function TeamUnits({ nodes, depth }: { nodes: UnitNode[]; depth: number }) {
  const bodies = nodes.filter((node) => node.unit.type === "governing_body");
  const others = nodes.filter((node) => node.unit.type !== "governing_body");
  const branches = others.filter((node) => node.children.length > 0);
  const leaves = others.filter((node) => node.children.length === 0);
  const groups = [branches, leaves].filter((group) => group.length > 0);
  return (
    <div className="space-y-4">
      {bodies.length > 0 ? (
        <ul className="space-y-4">
          {bodies.map((node) => (
            <UnitBranch key={node.unit.id} node={node} depth={depth} />
          ))}
        </ul>
      ) : null}
      {groups.length > 0 ? (
        <div className={cn("grid items-start gap-4", groups.length > 1 && "@4xl:grid-cols-2")}>
          {groups.map((group) => (
            <ul
              key={group === branches ? "branches" : "leaves"}
              className={cn("grid min-w-0 items-start gap-4", groups.length === 1 && "@4xl:grid-cols-2")}
            >
              {group.map((node) => (
                <UnitBranch key={node.unit.id} node={node} depth={depth} />
              ))}
            </ul>
          ))}
        </div>
      ) : null}
    </div>
  );
}

// The titles follow the depth of the tree, for those who read it by its headings.
const HEADINGS = ["h2", "h3", "h4", "h5", "h6"] as const;

/** A unit: its name, its type, how many they are, who leads it, and the others on request. */
function UnitSummary({ node, depth }: { node: UnitNode; depth: number }) {
  const t = useTranslations("OrgChart");
  const [open, setOpen] = useState(false);
  const listId = useId();
  const leaders = node.people.filter((person) => person.membership.role.is_leadership);
  const leaderIds = new Set(leaders.map((person) => person.member.id));
  // Every individual in this unit and all its children not already shown in the direct leaders strip.
  const others = node.allPeople.filter((person) => !leaderIds.has(person.member.id));
  const isRoot = node.unit.type === "root";
  const Heading = HEADINGS[Math.min(depth, HEADINGS.length - 1)];

  return (
    <div className="@container">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
          {isRoot ? <span className="heading-mark" aria-hidden="true" /> : null}
          {/* Unit names are data, shown as saved in the ERP. */}
          <Heading
            className={cn(
              "min-w-0 leading-snug font-bold tracking-wide break-words text-navy",
              isRoot ? "heading text-xl" : "font-display text-base uppercase",
            )}
          >
            <Link href={`/org-chart/${node.unit.id}`} className="hover:text-racing">
              {node.unit.name}
            </Link>
          </Heading>
          {node.unit.short_name ? <Badge>{node.unit.short_name}</Badge> : null}
        </div>
        <span
          className={cn("shrink-0 text-muted", isRoot ? "mt-1 text-sm font-semibold" : "mt-0.5 text-xs font-medium")}
        >
          {t("total", { count: node.total, shown: String(node.total) })}
        </span>
      </div>
      <div className="mt-0.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs">
        <p className="text-muted">{t(`types.${node.unit.type}`)}</p>
        {others.length > 0 ? (
          <button
            type="button"
            aria-expanded={open}
            aria-controls={listId}
            onClick={() => setOpen((value) => !value)}
            className="-my-1 inline-flex items-center gap-1 rounded-sm py-1 text-start font-semibold text-navy hover:text-racing"
          >
            {open
              ? t("hideMembers")
              : t(leaders.length > 0 ? "showOthers" : "showMembers", { shown: String(others.length) })}
            <ChevronDown
              className={cn("size-3.5 shrink-0 transition-transform", open && "rotate-180")}
              aria-hidden="true"
            />
          </button>
        ) : null}
      </div>

      {leaders.length > 0 ? (
        <ul className="mt-3 flex flex-wrap gap-x-7 gap-y-3" aria-label={t("leaders")}>
          {leaders.map((person) => (
            <li key={person.membership.id} className="flex min-w-0 items-center gap-2.5">
              <PersonLine person={person} unitId={node.unit.id} />
            </li>
          ))}
        </ul>
      ) : null}

      {others.length > 0 && open ? (
        <ul id={listId} className="mt-3 grid gap-x-3 border-t border-line pt-2 @md:grid-cols-2 @3xl:grid-cols-3">
          {others.map((person) => (
            <li key={person.member.id} className="min-w-0">
              <Link
                href={`/members/${person.member.id}`}
                className="-mx-2 flex items-center gap-2.5 rounded-md px-2 py-1.5 transition-colors hover:bg-canvas"
              >
                <PersonLine person={person} unitId={node.unit.id} />
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

/** Someone's initials, name and role, with their own unit when it is one below. */
function PersonLine({ person: { member, membership }, unitId }: { person: UnitPerson; unitId: number }) {
  return (
    <>
      <Avatar firstName={member.first_name} lastName={member.last_name} seed={member.id} size="sm" />
      <span className="min-w-0 leading-tight break-words">
        <bdi className="block text-sm font-semibold text-ink rtl:text-right">
          {member.first_name} {member.last_name}
        </bdi>
        <span className="block text-xs text-muted">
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
}
