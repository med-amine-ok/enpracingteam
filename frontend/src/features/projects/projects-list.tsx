"use client";

import { FolderKanban, FolderPlus, GitBranch, Link2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonClassName } from "@/components/ui/button";
import { CarStage } from "@/components/ui/car-stage";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { LiveryLogo } from "@/components/ui/livery-logo";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { ProgressBar } from "@/components/ui/progress-bar";
import { Segmented } from "@/components/ui/segmented";
import { SelectField } from "@/components/ui/select-field";
import { UnitMark } from "@/components/ui/unit-mark";
import { useUnitLivery } from "@/features/members/use-members";
import {
  PROJECT_HEALTHS,
  PROJECT_HIERARCHY_ROLES,
  PROJECT_TYPES,
  type Project,
  type ProjectHealth,
  type ProjectHierarchyRole,
  type ProjectType,
} from "@/features/work/api";
import { HierarchyRoleBadge, ProjectHealthBadge, ProjectTypeBadge } from "@/features/work/badges";
import { useProjectCreating, useProjects } from "@/features/work/queries";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { ProjectRoadmap, progressOf } from "./project-roadmap";

export function ProjectsList() {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
  const tWorkflow = useTranslations("Workflow");
  const tErrors = useTranslations("Errors");
  const [scope, setScope] = useState<"all" | "mine">("all");
  const [view, setView] = useState<"cards" | "table" | "roadmap">("cards");
  const [projectType, setProjectType] = useState<ProjectType | "">("");
  const [hierarchyRole, setHierarchyRole] = useState<ProjectHierarchyRole | "">("");
  const [health, setHealth] = useState<ProjectHealth | "">("");
  const projects = useProjects(scope === "mine" ? { mine: true } : {});
  const creating = useProjectCreating();
  const shown =
    projects.data?.filter(
      (project) =>
        (!projectType || project.project_type === projectType) &&
        (!hierarchyRole || project.hierarchy_role === hierarchyRole) &&
        (!health || project.health === health),
    ) ?? [];

  return (
    <PageShell>
      <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")}>
        {creating.data?.can_create ? (
          <Link href="/projects/wizard" className={buttonClassName("primary", "md")}>
            <FolderPlus className="size-4" aria-hidden="true" />
            {t("newProject")}
          </Link>
        ) : null}
      </PageHeader>
      <div className="space-y-3">
        <div className="flex flex-wrap items-end gap-3">
          <Segmented
            label={t("scopeLabel")}
            value={scope}
            onChange={setScope}
            options={[
              { value: "all", label: t("all") },
              { value: "mine", label: t("mine") },
            ]}
            className="h-11"
          />
          <FilterBar label={tWorkflow("filters")} active={Number(!!projectType) + Number(!!hierarchyRole)}>
            <SelectField
              label={t("typeFilterLabel")}
              value={projectType}
              onChange={(event) => {
                const next = event.target.value as ProjectType | "";
                setProjectType(next);
                if (next === "club") {
                  setHierarchyRole("");
                }
              }}
            >
              <option value="">{t("allTypes")}</option>
              {PROJECT_TYPES.map((value) => (
                <option key={value} value={value}>
                  {tWork(`projectType.${value}`)}
                </option>
              ))}
            </SelectField>
            <SelectField
              label={t("hierarchyFilterLabel")}
              value={hierarchyRole}
              onChange={(event) => setHierarchyRole(event.target.value as ProjectHierarchyRole | "")}
            >
              <option value="">{t("allHierarchies")}</option>
              {PROJECT_HIERARCHY_ROLES.map((value) => (
                <option key={value} value={value}>
                  {tWork(`hierarchyRole.${value}`)}
                </option>
              ))}
            </SelectField>
          </FilterBar>
          <div className="min-w-0 md:ms-auto">
            <Segmented
              label={t("viewLabel")}
              value={view}
              onChange={setView}
              options={[
                { value: "cards", label: t("view.cards") },
                { value: "table", label: t("view.table") },
                { value: "roadmap", label: t("view.roadmap") },
              ]}
              className="h-11"
            />
          </div>
        </div>
        <Segmented
          label={t("healthLabel")}
          value={health}
          onChange={setHealth}
          options={[
            { value: "", label: t("allHealths") },
            ...PROJECT_HEALTHS.map((value) => ({ value, label: tWork(`projectHealth.${value}`) })),
          ]}
        />
      </div>

      {projects.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(projects.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => projects.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !projects.data ? (
        <ul className={cardGrid} aria-hidden="true">
          {Array.from({ length: 3 }, (_, index) => (
            <li key={index} className="h-80 animate-pulse rounded-lg border border-line bg-surface" />
          ))}
        </ul>
      ) : shown.length === 0 ? (
        <EmptyState icon={<FolderKanban />} title={t("empty")} />
      ) : view === "roadmap" ? (
        <ProjectRoadmap projects={shown} />
      ) : view === "table" ? (
        <ProjectsTable projects={shown} />
      ) : (
        <ul className={cardGrid}>
          {shown.map((project) => (
            <ProjectCard key={project.id} project={project} />
          ))}
        </ul>
      )}
    </PageShell>
  );
}

const cardGrid = "grid gap-4 sm:grid-cols-2 xl:grid-cols-3";

function managerOf(project: Project) {
  return project.project_manager ? `${project.project_manager.first_name} ${project.project_manager.last_name}` : null;
}

/** The project it belongs to: the program of a Part, the technical project a club one is linked to. */
function RelatedProject({ project }: { project: Project }) {
  const t = useTranslations("Projects");
  const program = project.parent_project;
  const technical = project.related_technical_project;
  if (!program && !technical) {
    return null;
  }
  const Icon = program ? GitBranch : Link2;
  return (
    <span className="inline-flex min-w-0 items-center gap-1">
      <Icon className="size-3 shrink-0" aria-hidden="true" />
      {program ? t("parentProgram", { name: program.name }) : t("relatedTechnicalProject", { name: technical!.name })}
    </span>
  );
}

/** How many Parts it has. */
function PartsCount({ project }: { project: Project }) {
  const t = useTranslations("Projects");
  const count = project.sub_projects.length;
  return count > 0 ? <span>{t("subProjectsCount", { count, shown: String(count) })}</span> : null;
}

function ProjectsTable({ projects }: { projects: Project[] }) {
  const t = useTranslations("Projects");
  const unitLivery = useUnitLivery();
  const columns: Column<Project>[] = [
    {
      key: "project",
      header: t("table.project"),
      className: "@3xl:min-w-48",
      cell: (project) => (
        <div className="min-w-0 leading-snug">
          <Link
            href={`/projects/${project.id}`}
            dir="auto"
            className="font-semibold break-words text-navy after:absolute after:inset-0 hover:text-racing"
          >
            {project.name}
          </Link>
          <p className="mt-0.5 text-xs text-muted">
            {project.parent_project || project.related_technical_project ? (
              <RelatedProject project={project} />
            ) : (
              <PartsCount project={project} />
            )}
          </p>
        </div>
      ),
    },
    { key: "type", header: t("table.type"), cell: (project) => <ProjectTypeBadge type={project.project_type} /> },
    {
      key: "hierarchy",
      header: t("table.hierarchy"),
      cell: (project) =>
        project.hierarchy_role ? (
          <HierarchyRoleBadge role={project.hierarchy_role} />
        ) : (
          <span className="text-muted">—</span>
        ),
    },
    {
      key: "unit",
      header: t("table.unit"),
      cell: (project) => (
        <UnitMark color={unitLivery(project.org_unit.code, project.org_unit.type).color}>
          {project.org_unit.name}
        </UnitMark>
      ),
    },
    {
      key: "manager",
      header: t("table.manager"),
      cell: (project) => managerOf(project) ?? <span className="text-muted">{t("noManager")}</span>,
    },
    {
      key: "progress",
      header: t("table.progress"),
      cell: (project) => (
        <span className="flex items-center gap-2.5">
          <ProgressBar value={progressOf(project)} label={t("progressLabel")} className="block w-24" />
          <span className="font-display text-sm font-bold text-navy tabular-nums">{progressOf(project)}%</span>
        </span>
      ),
    },
    { key: "health", header: t("table.health"), cell: (project) => <ProjectHealthBadge health={project.health} /> },
  ];
  return <DataTable label={t("title")} columns={columns} rows={projects} rowKey={(project) => project.id} />;
}

/** A project: the car of the department it belongs to, then its state, its name and how far it is, always in the
 * same place. */
function ProjectCard({ project }: { project: Project }) {
  const unitLivery = useUnitLivery();
  const t = useTranslations("Projects");
  const colours = unitLivery(project.org_unit.code, project.org_unit.type);
  const progress = progressOf(project);
  const manager = managerOf(project);
  return (
    <li>
      <Link
        href={`/projects/${project.id}`}
        className="group relative flex h-full flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card-hover"
      >
        <CarStage livery={colours} className="h-28 shrink-0 px-4 py-3.5">
          <span className="flex items-center gap-3 text-sm leading-tight font-semibold">
            <LiveryLogo livery={colours} />
            <bdi className="line-clamp-2">{project.org_unit.name}</bdi>
          </span>
        </CarStage>
        <div className="flex flex-1 flex-col gap-4 p-4 sm:p-5">
          <div className="space-y-2.5">
            <div className="flex flex-wrap gap-1.5">
              <ProjectHealthBadge health={project.health} />
              <ProjectTypeBadge type={project.project_type} />
              <HierarchyRoleBadge role={project.hierarchy_role} />
            </div>
            {/* Project names are data, shown as saved in the ERP. */}
            <h2
              dir="auto"
              className="heading text-start text-2xl leading-tight font-bold tracking-wide break-words text-navy rtl:text-right"
            >
              {project.name}
            </h2>
            <p className="text-sm text-muted">{manager ? t("managedBy", { name: manager }) : t("noManager")}</p>
          </div>
          <div className="mt-auto space-y-2">
            <div className="flex flex-wrap items-end justify-between gap-x-3 gap-y-1">
              <p className="heading text-4xl leading-none font-bold text-navy tabular-nums" aria-hidden="true">
                {progress}%
              </p>
              <p className="flex flex-wrap items-baseline gap-x-2 text-sm text-muted">
                {project.deliverables_blocked > 0 ? (
                  <span className="font-semibold text-racing-strong">
                    {t("blocked", {
                      count: project.deliverables_blocked,
                      shown: String(project.deliverables_blocked),
                    })}
                  </span>
                ) : null}
                <span>
                  {t("deliverablesDone", {
                    done: String(project.deliverables_done),
                    total: String(project.deliverables_total),
                  })}
                </span>
              </p>
            </div>
            <ProgressBar value={progress} label={t("progressLabel")} className="block" />
            {/* Kept when empty, so that the bars of a line stay level. */}
            <p className="flex min-h-4 flex-wrap gap-x-3 gap-y-1 text-xs text-muted">
              <RelatedProject project={project} />
              <PartsCount project={project} />
              {project.subsystems_count > 0 ? (
                <span>
                  {t("subsystems", { count: project.subsystems_count, shown: String(project.subsystems_count) })}
                </span>
              ) : null}
            </p>
          </div>
        </div>
      </Link>
    </li>
  );
}
