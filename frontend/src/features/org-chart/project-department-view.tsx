"use client";

import {
  Building2,
  ChevronDown,
  ChevronRight,
  ChevronsUpDown,
  Compass,
  Crown,
  ExternalLink,
  Flame,
  Layers,
  Shield,
  Zap,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { Fragment, useState } from "react";
import { Avatar } from "@/components/ui/avatar";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import type {
  OrgStructureChildSubsystem,
  OrgStructureDepartment,
  OrgStructurePerson,
  OrgStructureProgram,
  OrgStructureProject,
  OrgStructureSubsystem,
  OrgUnitProjectStructure,
} from "@/features/members/api";
import { useOrgUnitProjectStructure } from "@/features/members/use-members";
import type { ProjectHealth, ProjectHierarchyRole, ProjectType, SubsystemStatus } from "@/features/work/api";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

const HEALTH_TONES: Record<ProjectHealth, BadgeTone> = {
  planning: "neutral",
  on_track: "success",
  at_risk: "warning",
  on_hold: "warning",
  completed: "strong",
};

const SUBSYSTEM_STATUS_TONES: Record<SubsystemStatus, BadgeTone> = {
  planned: "neutral",
  active: "success",
  blocked: "danger",
  complete: "strong",
};

const VALID_PROJECT_TYPES = new Set<ProjectType>(["club", "technical"]);
const VALID_HIERARCHY_ROLES = new Set<ProjectHierarchyRole>(["program", "part"]);

function isProjectType(value: string): value is ProjectType {
  return VALID_PROJECT_TYPES.has(value as ProjectType);
}

function isHierarchyRole(value: string): value is ProjectHierarchyRole {
  return VALID_HIERARCHY_ROLES.has(value as ProjectHierarchyRole);
}

function isProjectHealth(value: string): value is ProjectHealth {
  return value in HEALTH_TONES;
}

function normalizeSubsystemStatus(value: string): SubsystemStatus | null {
  if (value === "in_progress") {
    return "active";
  }
  if (value === "completed") {
    return "complete";
  }
  if (value === "planned" || value === "active" || value === "blocked" || value === "complete") {
    return value;
  }
  return null;
}

function countSubsystems(departments: OrgStructureDepartment[]): number {
  return departments.reduce(
    (sum, dept) => sum + dept.subsystems.reduce((subSum, sub) => subSum + 1 + sub.children.length, 0),
    0,
  );
}

function projectVisualMeta(project: OrgStructureProject) {
  const code = (project.code ?? "").toLowerCase();
  if (code.startsWith("ev-") || code === "ev") {
    return {
      icon: Zap,
      accent: "bg-emerald-600",
      pill: "bg-emerald-50 text-emerald-800 border-emerald-200",
    };
  }
  if (code.startsWith("ic-") || code === "ic") {
    return {
      icon: Flame,
      accent: "bg-racing",
      pill: "bg-red-50 text-racing border-red-200",
    };
  }
  return {
    icon: Compass,
    accent: "bg-navy",
    pill: "bg-slate-100 text-navy border-slate-200",
  };
}

/**
 * Compact, collapsible project-centric org-chart view for Project Department and technical teams:
 * Programs (e.g., Formula Student 2026-2027 with collapsible EV / IC Parts, or single-build Programs
 * like MATE ROV Pioneer 2027 owning departments/subsystems directly). Inside each open card:
 *   1. Single-row Leadership strip: Project Manager (Team Lead) + Team Board
 *   2. Aligned Department tables: Head + Subsystems (including nested HV/LV trees) | Main | Junior
 */
export function ProjectDepartmentView({ unitId }: { unitId: number }) {
  const t = useTranslations("OrgChart");
  const structure = useOrgUnitProjectStructure(unitId, true);

  if (structure.error) {
    return <LoadError error={structure.error} />;
  }
  if (!structure.data) {
    return (
      <div className="space-y-3" aria-hidden="true">
        <Card>
          <LinesPlaceholder lines={3} />
        </Card>
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      </div>
    );
  }

  return <ProjectStructureContent data={structure.data} t={t} />;
}

function ProjectStructureContent({
  data,
  t,
}: {
  data: OrgUnitProjectStructure;
  t: ReturnType<typeof useTranslations<"OrgChart">>;
}) {
  const allProjectIds = data.programs.flatMap((program) =>
    program.parts.length > 0 ? program.parts.map((part) => part.id) : [program.id],
  );
  const firstId = allProjectIds[0];
  const [openIds, setOpenIds] = useState<Set<number>>(() => new Set(firstId !== undefined ? [firstId] : []));

  const toggleProject = (id: number) => {
    setOpenIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const setGroupOpen = (ids: number[], open: boolean) => {
    setOpenIds((prev) => {
      const next = new Set(prev);
      for (const id of ids) {
        if (open) {
          next.add(id);
        } else {
          next.delete(id);
        }
      }
      return next;
    });
  };

  if (data.programs.length === 0) {
    return (
      <Card title={t("projectsTitle")}>
        <p className="text-sm text-muted">{t("noProjects")}</p>
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      {data.department_heads.length > 0 ? (
        <section
          aria-label={t("projectView.departmentLead")}
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface px-4 py-2.5 shadow-xs"
        >
          <div className="flex items-center gap-2 text-2xs font-bold tracking-[0.16em] text-muted uppercase">
            <Building2 className="size-3.5 text-racing" aria-hidden="true" />
            <span>{t("projectView.departmentLead")}</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {data.department_heads.map((head) => (
              <PersonPill key={head.id} person={head} emphasize />
            ))}
          </div>
        </section>
      ) : null}

      {data.programs.map((program) =>
        program.parts.length > 0 ? (
          <ProgramBlock
            key={program.id}
            program={program}
            openIds={openIds}
            onToggle={toggleProject}
            onSetAll={(open) =>
              setGroupOpen(
                program.parts.map((part) => part.id),
                open,
              )
            }
          />
        ) : (
          <ProjectAccordionCard
            key={program.id}
            project={{
              id: program.id,
              code: program.code,
              name: program.name,
              project_type: program.project_type,
              hierarchy_role: program.hierarchy_role,
              status: program.status,
              health: program.health,
              org_unit: program.org_unit,
              project_manager: program.project_manager,
              team_board: program.team_board,
              departments: program.departments,
            }}
            isOpen={openIds.has(program.id)}
            onToggle={() => toggleProject(program.id)}
          />
        ),
      )}
    </div>
  );
}

function ProgramBlock({
  program,
  openIds,
  onToggle,
  onSetAll,
}: {
  program: OrgStructureProgram;
  openIds: Set<number>;
  onToggle: (id: number) => void;
  onSetAll: (open: boolean) => void;
}) {
  const t = useTranslations("OrgChart");
  const totalSubsystems = program.parts.reduce((sum, part) => sum + countSubsystems(part.departments), 0);
  const allOpen = program.parts.length > 0 && program.parts.every((part) => openIds.has(part.id));

  return (
    <section aria-label={program.name} className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
      {/* Compact single-row program header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-navy/[0.03] px-4 py-3 sm:px-5">
        <div className="flex min-w-0 flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-racing/10 px-2.5 py-0.5 text-2xs font-bold tracking-wider text-racing uppercase">
            <Layers className="size-3" aria-hidden="true" />
            {t("projectView.programEyebrow")}
          </span>
          <Link
            href={`/projects/${program.id}`}
            className="group inline-flex items-center gap-1.5 font-display text-xl font-extrabold tracking-wide text-navy uppercase transition-colors hover:text-racing"
          >
            <bdi dir="auto">{program.name}</bdi>
            <ExternalLink
              className="size-3.5 opacity-50 transition-opacity group-hover:opacity-100"
              aria-hidden="true"
            />
          </Link>
          <HealthBadge health={program.health} />
          <span className="text-xs text-muted">
            {t("projectView.programSummary", {
              parts: program.parts.length,
              subsystems: totalSubsystems,
            })}
          </span>
        </div>

        {program.parts.length > 1 ? (
          <button
            type="button"
            onClick={() => onSetAll(!allOpen)}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-2.5 py-1 text-xs font-semibold text-navy transition-colors hover:border-navy/40 hover:text-racing"
          >
            <ChevronsUpDown className="size-3.5" aria-hidden="true" />
            <span>{allOpen ? t("projectView.collapseAll") : t("projectView.expandAll")}</span>
          </button>
        ) : null}
      </div>

      {/* Collapsible split project cards (EV / IC) */}
      <div className="space-y-3 bg-canvas/40 p-3 sm:p-4">
        {program.parts.map((part) => (
          <ProjectAccordionCard
            key={part.id}
            project={part}
            isOpen={openIds.has(part.id)}
            onToggle={() => onToggle(part.id)}
          />
        ))}
      </div>
    </section>
  );
}

function ProjectAccordionCard({
  project,
  isOpen,
  onToggle,
}: {
  project: OrgStructureProject;
  isOpen: boolean;
  onToggle: () => void;
}) {
  const t = useTranslations("OrgChart");
  const tWork = useTranslations("Work");
  const meta = projectVisualMeta(project);
  const Icon = meta.icon;
  const subCount = countSubsystems(project.departments);

  return (
    <article
      aria-label={project.name}
      className="relative overflow-hidden rounded-lg border border-line bg-surface shadow-xs"
    >
      {/* Left accent stripe */}
      <span className={cn("absolute inset-y-0 start-0 w-1", meta.accent)} aria-hidden="true" />

      {/* Accordion header row */}
      <div className="flex flex-wrap items-center justify-between gap-2 py-2.5 ps-3 pe-3 sm:ps-4 sm:pe-4">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={isOpen}
          aria-label={
            isOpen
              ? t("projectView.collapseProject", { name: project.name })
              : t("projectView.expandProject", { name: project.name })
          }
          className="group flex min-w-0 flex-1 flex-wrap items-center gap-2 text-start"
        >
          {isOpen ? (
            <ChevronDown className="size-4 shrink-0 text-navy transition-transform" aria-hidden="true" />
          ) : (
            <ChevronRight
              className="size-4 shrink-0 text-muted transition-transform group-hover:text-navy rtl:rotate-180"
              aria-hidden="true"
            />
          )}
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-2xs font-bold uppercase",
              meta.pill,
            )}
          >
            <Icon className="size-3" aria-hidden="true" />
            {isProjectType(project.project_type) ? tWork(`projectType.${project.project_type}`) : project.project_type}
            {" · "}
            {isHierarchyRole(project.hierarchy_role)
              ? tWork(`hierarchyRole.${project.hierarchy_role}`)
              : project.hierarchy_role}
          </span>
          <span
            dir="auto"
            className="font-display text-lg font-extrabold tracking-wide text-navy uppercase transition-colors group-hover:text-racing"
          >
            {project.name}
          </span>
          <HealthBadge health={project.health} />
          <span className="text-xs text-muted">
            {t("projectView.partCounts", {
              departments: project.departments.length,
              subsystems: subCount,
            })}
          </span>
        </button>

        <Link
          href={`/projects/${project.id}`}
          className="inline-flex shrink-0 items-center gap-1 rounded-md border border-line bg-canvas/70 px-2.5 py-1 text-xs font-medium text-navy transition-colors hover:border-navy/40 hover:text-racing"
        >
          <span>{t("projectView.openProject")}</span>
          <ExternalLink className="size-3" aria-hidden="true" />
        </Link>
      </div>

      {/* Collapsible body */}
      {isOpen ? (
        <div className="border-t border-line">
          {/* 1. Single compact leadership strip: PM (Team Lead) + Team Board */}
          <div className="grid gap-3 border-b border-line bg-canvas/60 px-4 py-3 lg:grid-cols-[auto_1px_1fr] lg:items-center">
            <section aria-label={t("projectView.projectManager")} className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center gap-1.5 text-2xs font-bold tracking-[0.14em] text-navy uppercase">
                <Crown className="size-3.5 text-racing" aria-hidden="true" />
                {t("projectView.projectManager")}
              </span>
              {project.project_manager ? (
                <PersonPill person={project.project_manager} emphasize />
              ) : (
                <span className="text-xs text-muted">{t("projectView.unassignedPm")}</span>
              )}
            </section>

            <span className="hidden self-stretch bg-line lg:block" aria-hidden="true" />

            <section aria-label={t("projectView.teamBoard")} className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 text-2xs font-bold tracking-[0.14em] text-navy uppercase">
                <Shield className="size-3.5 text-navy" aria-hidden="true" />
                {t("projectView.teamBoard")}
                <span className="py-0.2 rounded-full bg-navy/10 px-1.5 text-[10px] font-bold text-navy">
                  {project.team_board.length}
                </span>
              </span>
              {project.team_board.length > 0 ? (
                <ul className="flex flex-wrap items-center gap-1.5">
                  {project.team_board.map((member) => (
                    <li key={member.id}>
                      <PersonPill person={member} />
                    </li>
                  ))}
                </ul>
              ) : (
                <span className="text-xs text-muted">{t("projectView.noTeamBoard")}</span>
              )}
            </section>
          </div>

          {/* 2. Participating departments -> aligned table of Subsystems | Main | Junior */}
          <div className="space-y-3 p-3 sm:p-4">
            {project.departments.length === 0 ? (
              <p className="rounded-md border border-dashed border-line px-3 py-2.5 text-xs text-muted">
                {t("projectView.noDepartments")}
              </p>
            ) : (
              project.departments.map((dept) => <DepartmentTable key={dept.id} dept={dept} />)
            )}
          </div>
        </div>
      ) : null}
    </article>
  );
}

function DepartmentTable({ dept }: { dept: OrgStructureDepartment }) {
  const t = useTranslations("OrgChart");
  const subTotal = dept.subsystems.reduce((sum, s) => sum + 1 + s.children.length, 0);
  const hasUnassigned = dept.unassigned_main_members.length > 0 || dept.unassigned_junior_members.length > 0;

  return (
    <section aria-label={dept.name} className="overflow-hidden rounded-lg border border-line bg-surface">
      {/* Department bar + Department Head */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-navy/[0.03] px-3.5 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={`/org-chart/${dept.id}`}
            className="font-display text-sm font-bold tracking-wide text-navy uppercase transition-colors hover:text-racing"
          >
            <bdi dir="auto">{dept.name}</bdi>
          </Link>
          <span className="text-2xs font-medium text-muted">
            · {t("projectView.subsystemsCount", { count: subTotal, shown: String(subTotal) })}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-2xs font-bold tracking-wider text-muted uppercase">
            {t("projectView.departmentHead")}
          </span>
          {dept.heads.length > 0 ? (
            dept.heads.map((head) => <PersonPill key={head.id} person={head} emphasize />)
          ) : (
            <span className="text-xs text-muted">{t("admin.noHead")}</span>
          )}
        </div>
      </div>

      {/* Aligned 3-column table: Subsystem | Main | Junior */}
      {dept.subsystems.length === 0 && !hasUnassigned ? (
        <p className="px-3.5 py-2.5 text-xs text-muted">{t("projectView.noSubsystems")}</p>
      ) : (
        <div>
          <div className="hidden border-b border-line bg-canvas/60 px-3.5 py-1.5 text-[11px] font-bold tracking-wider text-muted uppercase md:grid md:grid-cols-[minmax(220px,1.25fr)_1fr_1fr] md:gap-3">
            <span>{t("projectView.subsystemColumn")}</span>
            <span className="text-emerald-800">{t("level.main")}</span>
            <span className="text-amber-800">{t("level.junior")}</span>
          </div>

          <div className="divide-y divide-line/70">
            {dept.subsystems.map((sub) => (
              <SubsystemRows key={sub.id} subsystem={sub} />
            ))}

            {hasUnassigned ? (
              <div className="grid grid-cols-1 items-center gap-2 bg-canvas/30 px-3.5 py-2 md:grid-cols-[minmax(220px,1.25fr)_1fr_1fr] md:gap-3">
                <span className="text-xs font-medium text-muted italic">{t("projectView.unassignedDeptMembers")}</span>
                <MemberCell members={dept.unassigned_main_members} level="main" />
                <MemberCell members={dept.unassigned_junior_members} level="junior" />
              </div>
            ) : null}
          </div>
        </div>
      )}
    </section>
  );
}

function SubsystemRows({ subsystem }: { subsystem: OrgStructureSubsystem }) {
  const t = useTranslations("OrgChart");
  if (subsystem.children.length > 0) {
    const hasParentMembers = subsystem.main_members.length > 0 || subsystem.junior_members.length > 0;
    return (
      <Fragment>
        <div className="flex flex-wrap items-center justify-between gap-2 bg-canvas/50 px-3.5 py-2">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={`/subsystems/${subsystem.id}`}
              className="font-display text-xs font-bold tracking-wider text-navy uppercase hover:text-racing"
            >
              <bdi dir="auto">{subsystem.name}</bdi>
            </Link>
            <SubsystemStatusBadge status={subsystem.status} />
          </div>
          <span className="text-2xs text-muted">
            {t("projectView.subsystemsCount", {
              count: subsystem.children.length,
              shown: String(subsystem.children.length),
            })}
          </span>
        </div>
        {hasParentMembers ? <SingleSubsystemRow subsystem={subsystem} nested /> : null}
        {subsystem.children.map((child) => (
          <SingleSubsystemRow key={child.id} subsystem={child} nested />
        ))}
      </Fragment>
    );
  }
  return <SingleSubsystemRow subsystem={subsystem} />;
}

function SingleSubsystemRow({
  subsystem,
  nested = false,
}: {
  subsystem: OrgStructureSubsystem | OrgStructureChildSubsystem;
  nested?: boolean;
}) {
  return (
    <div className="grid grid-cols-1 items-center gap-1.5 px-3.5 py-2 transition-colors hover:bg-canvas/40 md:grid-cols-[minmax(220px,1.25fr)_1fr_1fr] md:gap-3">
      <div className={cn("flex min-w-0 flex-wrap items-center gap-2", nested && "border-s-2 border-navy/25 ps-3")}>
        <Link
          href={`/subsystems/${subsystem.id}`}
          className="text-sm font-medium text-ink transition-colors hover:text-racing"
        >
          <bdi dir="auto">{subsystem.name}</bdi>
        </Link>
        <SubsystemStatusBadge status={subsystem.status} />
      </div>
      <MemberCell members={subsystem.main_members} level="main" />
      <MemberCell members={subsystem.junior_members} level="junior" />
    </div>
  );
}

function MemberCell({ members, level }: { members: OrgStructurePerson[]; level: "main" | "junior" }) {
  const t = useTranslations("OrgChart");
  if (members.length === 0) {
    return <span className="hidden text-xs text-muted/60 md:inline">—</span>;
  }
  const dotTone = level === "main" ? "bg-emerald-600" : "bg-amber-500";
  const pillTone =
    level === "main"
      ? "border-emerald-200/80 bg-emerald-50/70 text-emerald-950 hover:border-emerald-400"
      : "border-amber-200/80 bg-amber-50/70 text-amber-950 hover:border-amber-400";

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="text-[10px] font-bold tracking-wider text-muted uppercase md:hidden">
        {t(`level.${level}`)}:
      </span>
      {members.map((person) => (
        <Link
          key={person.id}
          href={`/members/${person.id}`}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors",
            pillTone,
          )}
        >
          <span className={cn("size-1.5 shrink-0 rounded-full", dotTone)} aria-hidden="true" />
          <span>
            {person.first_name} {person.last_name}
          </span>
        </Link>
      ))}
    </div>
  );
}

function PersonPill({ person, emphasize = false }: { person: OrgStructurePerson; emphasize?: boolean }) {
  return (
    <Link
      href={`/members/${person.id}`}
      className={cn(
        "inline-flex max-w-full items-center gap-2 rounded-lg border px-2.5 py-1 text-xs transition-colors hover:border-navy/40",
        emphasize ? "border-navy/25 bg-surface shadow-2xs" : "border-line bg-surface",
      )}
    >
      <Avatar
        firstName={person.first_name}
        lastName={person.last_name}
        seed={person.id}
        size="sm"
        className="size-6 text-[10px]"
      />
      <span className="min-w-0 leading-tight">
        <span className="block truncate font-semibold text-navy">
          {person.first_name} {person.last_name}
        </span>
        {person.role_name ? <bdi className="block truncate text-[11px] text-muted">{person.role_name}</bdi> : null}
      </span>
    </Link>
  );
}

function HealthBadge({ health }: { health: string }) {
  const tWork = useTranslations("Work");
  const known: ProjectHealth = isProjectHealth(health) ? health : "on_track";
  return <Badge tone={HEALTH_TONES[known]}>{tWork(`projectHealth.${known}`)}</Badge>;
}

function SubsystemStatusBadge({ status }: { status: string }) {
  const tWork = useTranslations("Work");
  const normalized = normalizeSubsystemStatus(status);
  if (normalized) {
    return <Badge tone={SUBSYSTEM_STATUS_TONES[normalized]}>{tWork(`subsystemStatus.${normalized}`)}</Badge>;
  }
  return <Badge tone={status === "validation_requested" ? "warning" : "neutral"}>{status}</Badge>;
}
