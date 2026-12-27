"use client";

import { ChevronDown, ChevronsUpDown, Compass, ExternalLink, Flame, Zap } from "lucide-react";
import { useTranslations } from "next-intl";
import { Fragment, useState } from "react";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
import { ProjectHealthBadge, SubsystemStatusBadge } from "@/features/work/badges";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

const VALID_HEALTHS = new Set<ProjectHealth>(["planning", "on_track", "at_risk", "on_hold", "completed"]);
const VALID_PROJECT_TYPES = new Set<ProjectType>(["club", "technical"]);
const VALID_HIERARCHY_ROLES = new Set<ProjectHierarchyRole>(["program", "part"]);

function isProjectType(value: string): value is ProjectType {
  return VALID_PROJECT_TYPES.has(value as ProjectType);
}

function isHierarchyRole(value: string): value is ProjectHierarchyRole {
  return VALID_HIERARCHY_ROLES.has(value as ProjectHierarchyRole);
}

function isProjectHealth(value: string): value is ProjectHealth {
  return VALID_HEALTHS.has(value as ProjectHealth);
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

const PROJECT_ICONS = { ev: Zap, ic: Flame, other: Compass };

/** Electric, combustion or another project, from its code. */
function projectKind(code: string | null | undefined): keyof typeof PROJECT_ICONS {
  const key = (code ?? "").toLowerCase();
  if (key.startsWith("ev-") || key === "ev") {
    return "ev";
  }
  return key.startsWith("ic-") || key === "ic" ? "ic" : "other";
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
          className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-lg border border-line bg-surface px-4 py-3 shadow-card sm:px-5"
        >
          <span className="text-sm font-semibold text-muted">{t("projectView.departmentLead")}</span>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
            {data.department_heads.map((head) => (
              <PersonLink key={head.id} person={head} />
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
    <section aria-label={program.name} className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3.5 sm:px-5">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <Link
              href={`/projects/${program.id}`}
              className="heading flex min-w-0 items-center gap-2.5 text-xl leading-tight font-bold tracking-wide text-navy transition-colors hover:text-racing"
            >
              <span className="heading-mark" aria-hidden="true" />
              <bdi className="min-w-0 break-words rtl:text-right">{program.name}</bdi>
            </Link>
            <HealthBadge health={program.health} />
          </div>
          <p className="text-xs text-muted">
            {t("projectView.programEyebrow")}
            {" · "}
            {t("projectView.programSummary", {
              parts: program.parts.length,
              subsystems: totalSubsystems,
            })}
          </p>
        </div>

        {program.parts.length > 1 ? (
          <Button variant="secondary" size="sm" onClick={() => onSetAll(!allOpen)}>
            <ChevronsUpDown className="size-3.5" aria-hidden="true" />
            {allOpen ? t("projectView.collapseAll") : t("projectView.expandAll")}
          </Button>
        ) : null}
      </div>

      {/* The projects of the program (EV / IC), each one opened or closed. */}
      <div className="space-y-3 bg-canvas p-3 sm:p-4">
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
  const Icon = PROJECT_ICONS[projectKind(project.code)];

  return (
    <article aria-label={project.name} className="overflow-hidden rounded-md border border-line bg-surface shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-3 py-3 sm:px-4">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={isOpen}
          aria-label={
            isOpen
              ? t("projectView.collapseProject", { name: project.name })
              : t("projectView.expandProject", { name: project.name })
          }
          className="group flex min-w-0 flex-1 basis-60 items-center gap-3 rounded-sm text-start"
        >
          <span className="grid size-9 shrink-0 place-items-center rounded-md bg-canvas text-navy" aria-hidden="true">
            <Icon className="size-4" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <bdi className="font-display text-lg leading-tight font-bold tracking-wide break-words text-navy uppercase transition-colors group-hover:text-racing rtl:text-right">
                {project.name}
              </bdi>
              <HealthBadge health={project.health} />
            </span>
            <span className="mt-0.5 block text-xs text-muted">
              {isProjectType(project.project_type)
                ? tWork(`projectType.${project.project_type}`)
                : project.project_type}
              {" · "}
              {isHierarchyRole(project.hierarchy_role)
                ? tWork(`hierarchyRole.${project.hierarchy_role}`)
                : project.hierarchy_role}
              {" · "}
              {t("projectView.partCounts", {
                departments: project.departments.length,
                subsystems: countSubsystems(project.departments),
              })}
            </span>
          </span>
          <ChevronDown
            className={cn("size-4 shrink-0 text-muted transition-transform", isOpen && "rotate-180")}
            aria-hidden="true"
          />
        </button>

        <Link
          href={`/projects/${project.id}`}
          className="inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-muted transition-colors hover:text-racing"
        >
          {t("projectView.openProject")}
          <ExternalLink className="size-3.5" aria-hidden="true" />
        </Link>
      </div>

      {isOpen ? (
        <div className="border-t border-line">
          {/* Who leads it: its manager (Team Lead), then its Team Board. */}
          <div className="grid gap-x-8 gap-y-4 border-b border-line px-3 py-4 sm:px-4 lg:grid-cols-[minmax(12rem,auto)_minmax(0,1fr)]">
            <section aria-label={t("projectView.projectManager")} className="space-y-2">
              <p className="text-xs font-semibold text-muted">{t("projectView.projectManager")}</p>
              {project.project_manager ? (
                <PersonLink person={project.project_manager} />
              ) : (
                <p className="text-sm text-muted">{t("projectView.unassignedPm")}</p>
              )}
            </section>

            <section aria-label={t("projectView.teamBoard")} className="space-y-2">
              <p className="text-xs font-semibold text-muted">
                {t("projectView.teamBoard")} · {project.team_board.length}
              </p>
              {project.team_board.length > 0 ? (
                <ul className="flex flex-wrap gap-x-7 gap-y-3">
                  {project.team_board.map((member) => (
                    <li key={member.id} className="min-w-0">
                      <PersonLink person={member} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted">{t("projectView.noTeamBoard")}</p>
              )}
            </section>
          </div>

          <div className="divide-y divide-line">
            {project.departments.length === 0 ? (
              <p className="px-4 py-4 text-sm text-muted">{t("projectView.noDepartments")}</p>
            ) : (
              project.departments.map((dept) => <DepartmentTable key={dept.id} dept={dept} />)
            )}
          </div>
        </div>
      ) : null}
    </article>
  );
}

// Subsystem | Main | Junior: one line per subsystem, the names under each other.
const COLUMNS = "md:grid-cols-[minmax(13rem,1.25fr)_1fr_1fr] md:gap-4";

function DepartmentTable({ dept }: { dept: OrgStructureDepartment }) {
  const t = useTranslations("OrgChart");
  const subTotal = dept.subsystems.reduce((sum, s) => sum + 1 + s.children.length, 0);
  const hasUnassigned = dept.unassigned_main_members.length > 0 || dept.unassigned_junior_members.length > 0;

  return (
    <section aria-label={dept.name} className="px-3 py-4 sm:px-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="flex min-w-0 flex-wrap items-baseline gap-x-2.5">
          <Link
            href={`/org-chart/${dept.id}`}
            className="font-display text-base leading-snug font-bold tracking-wide break-words text-navy uppercase transition-colors hover:text-racing"
          >
            <bdi>{dept.name}</bdi>
          </Link>
          <span className="text-xs text-muted">
            {t("projectView.subsystemsCount", { count: subTotal, shown: String(subTotal) })}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <span className="text-xs font-semibold text-muted">{t("projectView.departmentHead")}</span>
          {dept.heads.length > 0 ? (
            dept.heads.map((head) => <PersonLink key={head.id} person={head} />)
          ) : (
            <span className="text-xs text-muted">{t("admin.noHead")}</span>
          )}
        </div>
      </div>

      {dept.subsystems.length === 0 && !hasUnassigned ? (
        <p className="mt-3 text-sm text-muted">{t("projectView.noSubsystems")}</p>
      ) : (
        <div className="mt-3 overflow-hidden rounded-md border border-line">
          <div
            className={cn(
              "hidden border-b border-line bg-canvas px-3 py-2 text-xs font-semibold text-muted md:grid",
              COLUMNS,
            )}
          >
            <span>{t("projectView.subsystemColumn")}</span>
            <span>{t("level.main")}</span>
            <span>{t("level.junior")}</span>
          </div>

          <div className="divide-y divide-line">
            {dept.subsystems.map((sub) => (
              <SubsystemRows key={sub.id} subsystem={sub} />
            ))}

            {hasUnassigned ? (
              <div className={cn("grid items-center gap-2 px-3 py-2.5", COLUMNS)}>
                <span className="text-xs text-muted">{t("projectView.unassignedDeptMembers")}</span>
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
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 bg-canvas px-3 py-2.5">
          <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
            <Link
              href={`/subsystems/${subsystem.id}`}
              className="text-sm font-bold break-words text-navy transition-colors hover:text-racing"
            >
              <bdi>{subsystem.name}</bdi>
            </Link>
            <StatusBadge status={subsystem.status} />
          </div>
          <span className="text-xs text-muted">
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
    <div className={cn("grid items-center gap-2 px-3 py-2.5 transition-colors hover:bg-canvas/60", COLUMNS)}>
      <div
        className={cn(
          "flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1",
          nested && "ms-1 border-s-2 border-line ps-3",
        )}
      >
        <Link
          href={`/subsystems/${subsystem.id}`}
          className="text-sm font-semibold break-words text-ink transition-colors hover:text-racing"
        >
          <bdi>{subsystem.name}</bdi>
        </Link>
        <StatusBadge status={subsystem.status} />
      </div>
      <MemberCell members={subsystem.main_members} level="main" />
      <MemberCell members={subsystem.junior_members} level="junior" />
    </div>
  );
}

function MemberCell({ members, level }: { members: OrgStructurePerson[]; level: "main" | "junior" }) {
  const t = useTranslations("OrgChart");
  if (members.length === 0) {
    return <span className="hidden text-sm text-muted md:inline">—</span>;
  }

  return (
    <div className="flex min-w-0 items-baseline gap-3 text-sm">
      <span className="w-16 shrink-0 text-xs text-muted md:hidden">{t(`level.${level}`)}</span>
      <span className="flex min-w-0 flex-wrap gap-x-3 gap-y-1">
        {members.map((person) => (
          <Link
            key={person.id}
            href={`/members/${person.id}`}
            className="text-ink underline decoration-line decoration-2 underline-offset-4 transition-colors hover:text-racing hover:decoration-racing"
          >
            <bdi>
              {person.first_name} {person.last_name}
            </bdi>
          </Link>
        ))}
      </span>
    </div>
  );
}

function PersonLink({ person }: { person: OrgStructurePerson }) {
  return (
    <Link href={`/members/${person.id}`} className="group/person inline-flex max-w-full items-center gap-2.5">
      <Avatar firstName={person.first_name} lastName={person.last_name} seed={person.id} size="sm" />
      <span className="min-w-0 leading-tight break-words">
        <bdi className="block text-sm font-semibold text-navy transition-colors group-hover/person:text-racing rtl:text-right">
          {person.first_name} {person.last_name}
        </bdi>
        {person.role_name ? <bdi className="block text-xs text-muted rtl:text-right">{person.role_name}</bdi> : null}
      </span>
    </Link>
  );
}

function HealthBadge({ health }: { health: string }) {
  return <ProjectHealthBadge health={isProjectHealth(health) ? health : "on_track"} />;
}

function StatusBadge({ status }: { status: string }) {
  const normalized = normalizeSubsystemStatus(status);
  if (normalized) {
    return <SubsystemStatusBadge status={normalized} />;
  }
  return <Badge tone={status === "validation_requested" ? "warning" : "neutral"}>{status}</Badge>;
}
