"use client";

import { useUnitLivery } from "@/features/members/use-members";
import { FolderKanban, FolderPlus, GitBranch, Layers, Link2, Sparkles, UserRound } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonClassName } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { Segmented } from "@/components/ui/segmented";
import { SelectField } from "@/components/ui/select-field";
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
import { ProgressBar } from "@/features/work/lifecycle-steps";
import { useProjectCreating, useProjects } from "@/features/work/queries";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { ProjectRoadmap, progressOf } from "./project-roadmap";

export function ProjectsList() {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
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
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")}>
        <div className="flex flex-wrap gap-2">
          {creating.data?.can_use_wizard ? (
            <Link href="/projects/wizard" className={buttonClassName("secondary", "md")}>
              <Sparkles className="size-4" aria-hidden="true" />
              {t("wizardButton")}
            </Link>
          ) : null}
          {creating.data?.can_create ? (
            <Link href="/projects/new" className={buttonClassName("primary", "md")}>
              <FolderPlus className="size-4" aria-hidden="true" />
              {t("newProject")}
            </Link>
          ) : null}
        </div>
      </PageHeader>
      <div className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-end gap-3">
            <Segmented
              label={t("scopeLabel")}
              value={scope}
              onChange={setScope}
              options={[
                { value: "all", label: t("all") },
                { value: "mine", label: t("mine") },
              ]}
            />
            <Segmented
              label={t("viewLabel")}
              value={view}
              onChange={setView}
              options={[
                { value: "cards", label: t("view.cards") },
                { value: "table", label: t("view.table") },
                { value: "roadmap", label: t("view.roadmap") },
              ]}
            />
            <div className="min-w-36">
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
            </div>
            <div className="min-w-40">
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
            </div>
          </div>
          <div role="group" aria-label={t("healthLabel")} className="flex flex-wrap gap-2">
            {(["", ...PROJECT_HEALTHS] as const).map((value) => (
              <button
                key={value || "all"}
                type="button"
                aria-pressed={health === value}
                onClick={() => setHealth(value)}
                className={cn(
                  "rounded-md border px-3 py-1.5 text-2xs font-semibold tracking-widest uppercase transition-colors",
                  health === value
                    ? "border-racing bg-racing text-white"
                    : "border-line bg-surface text-muted hover:border-racing hover:text-racing",
                )}
              >
                {value ? tWork(`projectHealth.${value}`) : t("allHealths")}
              </button>
            ))}
          </div>
        </div>
      </div>

      {projects.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(projects.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => projects.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !projects.data ? (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
          {Array.from({ length: 3 }, (_, index) => (
            <li key={index} className="h-48 animate-pulse rounded-xl border border-line bg-surface" />
          ))}
        </ul>
      ) : shown.length === 0 ? (
        <div className="grid place-items-center gap-3 rounded-xl border border-dashed border-line px-6 py-14 text-center">
          <FolderKanban className="size-8 text-muted" aria-hidden="true" />
          <p className="font-medium text-ink">{t("empty")}</p>
        </div>
      ) : view === "roadmap" ? (
        <ProjectRoadmap projects={shown} />
      ) : view === "table" ? (
        <ProjectsTable projects={shown} />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {shown.map((project) => (
            <ProjectCard key={project.id} project={project} />
          ))}
        </ul>
      )}
    </div>
  );
}

function ProjectsTable({ projects }: { projects: Project[] }) {
  const t = useTranslations("Projects");
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface shadow-card">
      <table className="w-full min-w-[48rem] text-sm">
        <thead>
          <tr className="border-b border-line bg-canvas text-start text-2xs font-semibold tracking-widest text-muted uppercase">
            <th className="px-4 py-3 text-start">{t("table.project")}</th>
            <th className="px-4 py-3 text-start">{t("table.type")}</th>
            <th className="px-4 py-3 text-start">{t("table.hierarchy")}</th>
            <th className="px-4 py-3 text-start">{t("table.unit")}</th>
            <th className="px-4 py-3 text-start">{t("table.manager")}</th>
            <th className="px-4 py-3 text-start">{t("table.progress")}</th>
            <th className="px-4 py-3 text-start">{t("table.health")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {projects.map((project) => {
            const progress = progressOf(project);
            return (
              <tr key={project.id} className="hover:bg-canvas/60">
                <td className="px-4 py-3">
                  <Link
                    href={`/projects/${project.id}`}
                    dir="auto"
                    className="font-display font-bold tracking-wide text-navy uppercase hover:underline"
                  >
                    {project.name}
                  </Link>
                  {project.parent_project ? (
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-muted">
                      <GitBranch className="size-3" aria-hidden="true" />
                      {t("parentProgram", { name: project.parent_project.name })}
                    </p>
                  ) : project.related_technical_project ? (
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-muted">
                      <Link2 className="size-3" aria-hidden="true" />
                      {t("relatedTechnicalProject", { name: project.related_technical_project.name })}
                    </p>
                  ) : project.sub_projects.length > 0 ? (
                    <p className="mt-0.5 text-xs text-muted">
                      {t("subProjectsCount", {
                        count: project.sub_projects.length,
                        shown: String(project.sub_projects.length),
                      })}
                    </p>
                  ) : null}
                </td>
                <td className="px-4 py-3">
                  <ProjectTypeBadge type={project.project_type} />
                </td>
                <td className="px-4 py-3">
                  {project.hierarchy_role ? (
                    <HierarchyRoleBadge role={project.hierarchy_role} />
                  ) : (
                    <span className="text-muted">—</span>
                  )}
                </td>
                <td className="px-4 py-3 text-muted">
                  <bdi>{project.org_unit.name}</bdi>
                </td>
                <td className="px-4 py-3 text-muted">
                  {project.project_manager
                    ? `${project.project_manager.first_name} ${project.project_manager.last_name}`
                    : t("noManager")}
                </td>
                <td className="px-4 py-3">
                  <div className="w-28 space-y-1">
                    <span className="font-display text-xs font-bold text-navy">{progress}%</span>
                    <ProgressBar done={project.tasks_done} total={project.tasks_total} label={t("progressLabel")} />
                  </div>
                </td>
                <td className="px-4 py-3">
                  <ProjectHealthBadge health={project.health} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ProjectCard({ project }: { project: Project }) {
  const unitLivery = useUnitLivery();
  const t = useTranslations("Projects");
  const colours = unitLivery(project.org_unit.code);
  const progress = progressOf(project);
  return (
    <li>
      <Link
        href={`/projects/${project.id}`}
        className="group relative flex h-full flex-col gap-4 overflow-hidden rounded-lg border border-line bg-surface p-5 pt-6 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card-hover"
      >
        <span className="absolute inset-x-0 top-0 h-1" style={{ background: colours.color }} aria-hidden="true" />
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            <ProjectTypeBadge type={project.project_type} />
            <HierarchyRoleBadge role={project.hierarchy_role} />
            <ProjectHealthBadge health={project.health} />
          </div>
          {project.parent_project ? (
            <p className="inline-flex items-center gap-1 text-xs text-muted">
              <GitBranch className="size-3" aria-hidden="true" />
              {t("parentProgram", { name: project.parent_project.name })}
            </p>
          ) : project.related_technical_project ? (
            <p className="inline-flex items-center gap-1 text-xs text-muted">
              <Link2 className="size-3" aria-hidden="true" />
              {t("relatedTechnicalProject", { name: project.related_technical_project.name })}
            </p>
          ) : null}
          {/* Project names are data, shown as saved in the ERP. */}
          <h2 dir="auto" className="text-start font-display text-xl font-bold tracking-wide text-navy uppercase">
            {project.name}
          </h2>
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
            <span className="inline-flex items-center gap-1">
              <Layers className="size-3.5" aria-hidden="true" />
              <bdi>{project.org_unit.name}</bdi>
            </span>
            <span className="inline-flex items-center gap-1">
              <UserRound className="size-3.5" aria-hidden="true" />
              {project.project_manager
                ? `${project.project_manager.first_name} ${project.project_manager.last_name}`
                : t("noManager")}
            </span>
          </p>
        </div>
        <div className="mt-auto space-y-2">
          <p className="font-display text-4xl leading-none font-bold text-navy" aria-hidden="true">
            {progress}%
          </p>
          <div className="flex items-baseline justify-between text-sm">
            <span className="font-medium text-ink">
              {t("tasksDone", { done: String(project.tasks_done), total: String(project.tasks_total) })}
            </span>
            {project.tasks_blocked > 0 ? (
              <span className="text-xs font-medium text-racing-strong">
                {t("blocked", { count: project.tasks_blocked, shown: String(project.tasks_blocked) })}
              </span>
            ) : null}
          </div>
          <ProgressBar done={project.tasks_done} total={project.tasks_total} label={t("progressLabel")} />
          {project.sub_projects.length > 0 ? (
            <p className="text-xs font-medium text-navy">
              {t("subProjectsCount", {
                count: project.sub_projects.length,
                shown: String(project.sub_projects.length),
              })}
            </p>
          ) : null}
          {project.subsystems_count > 0 ? (
            <p className="text-xs text-muted">
              {t("subsystems", { count: project.subsystems_count, shown: String(project.subsystems_count) })}
            </p>
          ) : null}
        </div>
      </Link>
    </li>
  );
}
