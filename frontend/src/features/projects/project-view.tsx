"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ClipboardList, Copy, Layers, Link2, Plus, Trash2, UserRound, Users, Zap } from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useParams, useSearchParams } from "next/navigation";
import { useState, type KeyboardEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { CarStage } from "@/components/ui/car-stage";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { LiveryLogo } from "@/components/ui/livery-logo";
import { PageShell } from "@/components/ui/page-shell";
import { tabBarClassName, tabClassName } from "@/components/ui/page-tabs";
import { ProjectSponsors } from "@/features/finance/sponsors/project-sponsors";
import { useOrgUnits, useUnitLivery } from "@/features/members/use-members";
import {
  PROJECT_STATUSES,
  SUBSYSTEM_STATUSES,
  deleteProject,
  tickStep,
  updateProject,
  updateSubsystemStatus,
  type ProjectDetail,
  type ProjectStatus,
  type StepState,
  type Subsystem,
  type SubsystemStatus,
} from "@/features/work/api";
import {
  HierarchyRoleBadge,
  ProjectHealthBadge,
  ProjectStatusBadge,
  ProjectTypeBadge,
  SubsystemStatusBadge,
} from "@/features/work/badges";
import { LifecycleSteps } from "@/features/work/lifecycle-steps";
import { refreshWork, useProject, useSubsystems } from "@/features/work/queries";
import { WorkOrdersTable } from "@/features/workflow/orders/work-orders-list";
import { useProjectOverview } from "@/features/workflow/queries";
import { DepartmentName } from "@/features/workflow/rows";
import { Fact, SummaryCard } from "@/features/workflow/summary-card";
import { Link, useRouter } from "@/i18n/navigation";
import { getDirection } from "@/i18n/routing";
import { ApiError } from "@/lib/api/errors";
import { errorText } from "@/lib/error-text";
import { CloneBlueprintModal } from "@/features/subsystems/clone-blueprint-modal";
import { DepartmentsField, departmentChoices, programDepartmentChoices } from "./departments-field";
import { progressOf } from "./project-roadmap";
import { ProjectTeamPanel } from "./project-team-panel";

type Tab = "work" | "subsystems" | "team";
const TABS: readonly string[] = ["work", "subsystems", "team"];

/** A project: its details, its work orders, its subsystems with their lifecycle, its team. */
export function ProjectView() {
  const t = useTranslations("Projects");
  const tErrors = useTranslations("Errors");
  const locale = useLocale();
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const project = useProject(Number(id));
  // ?tab=subsystems: the link of a notification about a subsystem opens its tab.
  const [tab, setTab] = useState<Tab>(() => {
    const wanted = params.get("tab");
    return wanted && TABS.includes(wanted) ? (wanted as Tab) : "work";
  });

  if (project.isError) {
    return (
      <PageShell>
        <BackToProjects />
        <Alert tone="error">{errorText(project.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!project.data) {
    return <ProjectPlaceholder />;
  }
  const data = project.data;
  const tabs: { key: Tab; label: string }[] = [
    { key: "work", label: t("tabWork") },
    {
      key: "subsystems",
      label: t("tabSubsystems", { count: data.subsystems_count, shown: String(data.subsystems_count) }),
    },
    { key: "team", label: t("tabTeam") },
  ];

  /** Arrow keys go from tab to tab (the other way round in Arabic); Home and End, to the ends. */
  function moveBetweenTabs(event: KeyboardEvent<HTMLButtonElement>) {
    const index = tabs.findIndex(({ key }) => key === tab);
    const forward = getDirection(locale) === "rtl" ? "ArrowLeft" : "ArrowRight";
    const backward = forward === "ArrowLeft" ? "ArrowRight" : "ArrowLeft";
    const next =
      event.key === forward
        ? (index + 1) % tabs.length
        : event.key === backward
          ? (index - 1 + tabs.length) % tabs.length
          : event.key === "Home"
            ? 0
            : event.key === "End"
              ? tabs.length - 1
              : null;
    if (next === null) {
      return;
    }
    event.preventDefault();
    setTab(tabs[next].key);
    document.getElementById(`tab-${tabs[next].key}`)?.focus();
  }

  return (
    <PageShell>
      <ProjectHeader project={data} />
      <div role="tablist" aria-label={t("sections")} className={tabBarClassName}>
        {tabs.map(({ key, label }) => (
          <button
            key={key}
            type="button"
            role="tab"
            id={`tab-${key}`}
            aria-selected={tab === key}
            aria-controls={`panel-${key}`}
            tabIndex={tab === key ? 0 : -1}
            onClick={() => setTab(key)}
            onKeyDown={moveBetweenTabs}
            className={tabClassName(tab === key)}
          >
            {label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "work" ? (
          <div className="space-y-5">
            <ProjectWork project={data} />
            <ProjectSponsors projectId={data.id} />
          </div>
        ) : null}
        {tab === "subsystems" ? <ProjectSubsystems project={data} /> : null}
        {tab === "team" ? <ProjectTeamPanel project={data} /> : null}
      </div>
    </PageShell>
  );
}

function BackToProjects() {
  const t = useTranslations("Projects");
  return <BackLink href="/projects">{t("backToProjects")}</BackLink>;
}

function ProjectPlaceholder() {
  return (
    <PageShell>
      <div className="h-5 w-32 animate-pulse rounded bg-line" aria-hidden="true" />
      <div className="h-52 animate-pulse rounded-lg bg-line" aria-hidden="true" />
      <Card>
        <LinesPlaceholder lines={3} />
      </Card>
    </PageShell>
  );
}

function ProjectHeader({ project }: { project: ProjectDetail }) {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
  const tWizard = useTranslations("Projects.wizard");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const unitLivery = useUnitLivery();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [blockingRelations, setBlockingRelations] = useState<Record<string, number> | null>(null);
  const changeStatus = useMutation({
    mutationFn: (status: ProjectStatus) => updateProject(project.id, { status }),
    onSettled: () => refreshWork(queryClient),
  });
  const removeProject = useMutation({
    mutationFn: () => deleteProject(project.id),
    onSuccess: async () => {
      await refreshWork(queryClient);
      router.push("/projects");
    },
    onError: (err) => {
      if (err instanceof ApiError && err.body && typeof err.body === "object" && "blocking_relations" in err.body) {
        const rels = (err.body as { blocking_relations?: Record<string, number> }).blocking_relations;
        setBlockingRelations(rels ?? null);
      }
    },
  });
  const date = (value: string) => format.dateTime(new Date(value), { dateStyle: "medium", numberingSystem: "latn" });

  const colours = unitLivery(project.org_unit.code, project.org_unit.type);
  const departments = project.effective_departments?.length ? project.effective_departments : project.departments;
  const clubProjects = project.related_club_projects ?? [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <BackToProjects />
        {/* What opens (the departments, the confirmation) comes under this line, on its whole width. */}
        {project.permissions.edit ? <ProjectDepartments project={project} /> : null}
        {project.can_delete && !confirmDelete ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className={project.permissions.edit ? "sm:-ms-1" : undefined}
            onClick={() => {
              setBlockingRelations(null);
              setConfirmDelete(true);
            }}
          >
            <Trash2 className="size-4" aria-hidden="true" />
            {t("deleteButton")}
          </Button>
        ) : null}
        {confirmDelete ? (
          <div className="order-last w-full space-y-3 rounded-lg border border-racing/40 bg-surface p-4 shadow-card sm:p-5">
            <p className="font-semibold text-ink">{t("deleteConfirmTitle", { name: project.name })}</p>
            <p className="text-sm text-muted">{t("deleteConfirmHint")}</p>
            {blockingRelations ? (
              <Alert tone="error">
                <div className="space-y-1">
                  <p>{t("deleteBlockedTitle")}</p>
                  <ul className="list-disc ps-5 text-xs">
                    {Object.entries(blockingRelations).map(([rel, count]) => (
                      <li key={rel}>
                        {rel}: {count}
                      </li>
                    ))}
                  </ul>
                </div>
              </Alert>
            ) : removeProject.isError ? (
              <Alert tone="error">{errorText(removeProject.error, tErrors)}</Alert>
            ) : null}
            <div className="flex flex-wrap gap-2">
              <Button type="button" size="sm" loading={removeProject.isPending} onClick={() => removeProject.mutate()}>
                {t("deleteConfirmAction")}
              </Button>
              <Button type="button" variant="secondary" size="sm" onClick={() => setConfirmDelete(false)}>
                {t("deleteCancel")}
              </Button>
            </div>
          </div>
        ) : null}
      </div>

      <CarStage livery={colours} size="hero" className="flex min-h-52 flex-col justify-between gap-6 p-5 sm:px-7">
        <p className="flex items-center gap-3 text-sm font-semibold text-white/90 md:max-w-[48%]">
          <LiveryLogo livery={colours} />
          <bdi>{project.org_unit.name}</bdi>
        </p>
        <div className="space-y-3 md:max-w-[50%]">
          <h1
            dir="auto"
            className="heading text-4xl leading-none font-extrabold break-words sm:text-5xl sm:leading-none rtl:text-right rtl:leading-tight"
          >
            {project.name}
          </h1>
          <p className="flex items-center gap-1.5 text-sm text-steel">
            <UserRound className="size-4 shrink-0" aria-hidden="true" />
            <span>
              {project.project_manager
                ? t("managedBy", {
                    name: `${project.project_manager.first_name} ${project.project_manager.last_name}`,
                  })
                : t("noManager")}
            </span>
          </p>
        </div>
      </CarStage>

      {changeStatus.isError ? <Alert tone="error">{errorText(changeStatus.error, tErrors)}</Alert> : null}

      <SummaryCard
        states={
          <>
            <Fact label={t("statusLabel")}>
              {project.permissions.edit ? (
                <select
                  aria-label={t("statusLabel")}
                  value={project.status}
                  disabled={changeStatus.isPending}
                  onChange={(event) => changeStatus.mutate(event.target.value as ProjectStatus)}
                  className={smallSelectClassName}
                >
                  {PROJECT_STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {tWork(`projectStatus.${status}`)}
                    </option>
                  ))}
                </select>
              ) : (
                <ProjectStatusBadge status={project.status} />
              )}
            </Fact>
            {project.status === "active" ? (
              <Fact label={t("healthFact")}>
                <ProjectHealthBadge health={project.health} />
              </Fact>
            ) : null}
            <Fact label={t("newType")}>
              <ProjectTypeBadge type={project.project_type} />
            </Fact>
            {project.hierarchy_role ? (
              <Fact label={t("newHierarchy")}>
                <HierarchyRoleBadge role={project.hierarchy_role} />
              </Fact>
            ) : null}
          </>
        }
        progress={progressOf(project)}
        progressLabel={t("progressLabel")}
        note={
          <p className="flex flex-wrap items-baseline gap-x-3 text-sm text-muted">
            <span>
              {t("deliverablesDone", {
                done: String(project.deliverables_done),
                total: String(project.deliverables_total),
              })}
            </span>
            {project.deliverables_blocked > 0 ? (
              <span className="font-semibold text-racing-strong">
                {t("blocked", { count: project.deliverables_blocked, shown: String(project.deliverables_blocked) })}
              </span>
            ) : null}
          </p>
        }
      >
        <Fact label={t("datesLabel")}>
          {project.start_date || project.end_date
            ? t("dates", {
                start: project.start_date ? date(project.start_date) : "…",
                end: project.end_date ? date(project.end_date) : "…",
              })
            : "—"}
        </Fact>
        {project.parent_project ? (
          <Fact label={tWizard("parentProgramLabel")}>
            <ProjectLink project={project.parent_project} />
          </Fact>
        ) : null}
        {project.related_technical_project ? (
          <Fact label={tWizard("relatedToLabel")}>
            <ProjectLink project={project.related_technical_project} />
          </Fact>
        ) : null}
        {departments.length > 0 ? (
          <Fact label={t("departmentsLabel")} className="sm:col-span-2">
            <ul className="flex flex-wrap gap-x-5 gap-y-1.5">
              {departments.map((unit) => (
                <li key={unit.id}>
                  <DepartmentName id={unit.id} name={unit.name} />
                </li>
              ))}
            </ul>
          </Fact>
        ) : null}
        {project.sub_projects.length > 0 ? (
          <Fact label={t("subProjectsTitle")} className="sm:col-span-2">
            <ProjectChips projects={project.sub_projects} />
          </Fact>
        ) : null}
        {clubProjects.length > 0 ? (
          <Fact label={t("relatedClubProjectsTitle")} className="sm:col-span-2">
            <ProjectChips projects={clubProjects} linked />
          </Fact>
        ) : null}
        {project.description ? (
          <Fact label={t("descriptionLabel")} className="col-span-full">
            <p
              dir="auto"
              className="max-w-prose leading-relaxed font-normal whitespace-pre-line text-ink rtl:text-right"
            >
              {project.description}
            </p>
          </Fact>
        ) : null}
      </SummaryCard>
    </div>
  );
}

const smallSelectClassName =
  "h-9 max-w-full rounded-md border border-line bg-surface px-2 text-sm font-medium text-ink shadow-xs focus:border-navy focus:ring-3 focus:ring-navy/10 focus:outline-none disabled:opacity-60";

function ProjectLink({ project }: { project: { id: number; name: string } }) {
  return (
    <Link href={`/projects/${project.id}`} className="font-semibold text-navy hover:text-racing hover:underline">
      <bdi>{project.name}</bdi>
    </Link>
  );
}

/** Other projects, with their status: the Parts of a program, or the club projects linked to this one. */
function ProjectChips({
  projects,
  linked = false,
}: {
  projects: { id: number; name: string; status: ProjectStatus }[];
  linked?: boolean;
}) {
  return (
    <ul className="flex flex-wrap gap-2">
      {projects.map((project) => (
        <li key={project.id} className="max-w-full">
          <Link
            href={`/projects/${project.id}`}
            className="inline-flex max-w-full items-center gap-2 rounded-md border border-line bg-canvas px-3 py-1.5 font-semibold text-navy transition-colors hover:border-navy"
          >
            {linked ? <Link2 className="size-3.5 shrink-0 text-muted" aria-hidden="true" /> : null}
            <bdi className="min-w-0">{project.name}</bdi>
            <ProjectStatusBadge status={project.status} />
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** Who leads the project chooses the departments taking part: their heads create and lead its work orders. */
function ProjectDepartments({ project }: { project: ProjectDetail }) {
  const t = useTranslations("Projects");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const units = useOrgUnits();
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<number[]>(project.departments.map((unit) => unit.id));
  const save = useMutation({
    mutationFn: (ids: number[]) => updateProject(project.id, { department_ids: ids }),
    onSuccess: () => setOpen(false),
    onSettled: () => refreshWork(queryClient),
  });
  if (!open) {
    return (
      <Button type="button" variant="secondary" size="sm" className="sm:ms-auto" onClick={() => setOpen(true)}>
        <Users className="size-4" aria-hidden="true" />
        {t("departmentsEdit")}
      </Button>
    );
  }
  return (
    <div className="order-last w-full space-y-4 rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5">
      {units.data ? (
        <DepartmentsField
          units={
            project.project_type === "technical"
              ? programDepartmentChoices(
                  units.data,
                  project.org_unit.id,
                  project.departments.map((unit) => unit.id),
                )
              : departmentChoices(units.data, project.org_unit.id)
          }
          value={chosen}
          onChange={setChosen}
        />
      ) : (
        <LinesPlaceholder lines={3} />
      )}
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <div className="flex gap-2">
        <Button type="button" size="sm" loading={save.isPending} onClick={() => save.mutate(chosen)}>
          {t("departmentsSave")}
        </Button>
        <Button type="button" variant="secondary" size="sm" onClick={() => setOpen(false)}>
          {t("departmentsCancel")}
        </Button>
      </div>
    </div>
  );
}

/** Its work orders, and its parts' for a program. Whoever does not head the department proposes one. */
function ProjectWork({ project }: { project: ProjectDetail }) {
  const t = useTranslations("Projects");
  const tOrders = useTranslations("WorkOrders");
  const tErrors = useTranslations("Errors");
  const overview = useProjectOverview(project.id);
  const query = { project: project.id };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-3xl flex-1 basis-80 text-sm text-muted">{t("workIntro")}</p>
        <div className="flex flex-wrap items-center gap-2">
          <Link href={{ pathname: "/work/orders/small-job", query }} className={buttonClassName("secondary", "sm")}>
            <Zap className="size-4" aria-hidden="true" />
            {tOrders("smallJob")}
          </Link>
          <Link href={{ pathname: "/work/orders/new", query }} className={buttonClassName("primary", "sm")}>
            <Plus className="size-4" aria-hidden="true" />
            {tOrders("newWorkOrder")}
          </Link>
        </div>
      </div>
      {overview.isError ? (
        <Alert tone="error">{errorText(overview.error, tErrors)}</Alert>
      ) : !overview.data ? (
        <LinesPlaceholder lines={4} />
      ) : overview.data.work_orders.length === 0 ? (
        <EmptyState icon={<ClipboardList />} title={t("noWorkOrders")} />
      ) : (
        <WorkOrdersTable orders={overview.data.work_orders} withBudget={false} />
      )}
    </div>
  );
}

function ProjectSubsystems({ project }: { project: ProjectDetail }) {
  const t = useTranslations("Projects");
  const tSub = useTranslations("Subsystems");
  const tErrors = useTranslations("Errors");
  const subsystems = useSubsystems(project.id);
  const [cloneOpen, setCloneOpen] = useState(false);

  if (subsystems.isError) {
    return <Alert tone="error">{errorText(subsystems.error, tErrors)}</Alert>;
  }
  if (!subsystems.data) {
    return <LinesPlaceholder lines={4} />;
  }
  const canCloneInto = Boolean(project.permissions.clone_blueprint);
  const names = new Map(subsystems.data.map((subsystem) => [subsystem.id, subsystem.name]));
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-3xl flex-1 basis-80 text-sm text-muted">
          {subsystems.data.length === 0 ? t("noSubsystems") : t("lifecycleIntro")}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          {canCloneInto ? (
            <Button type="button" variant="secondary" size="sm" onClick={() => setCloneOpen(true)}>
              <Copy className="size-4" aria-hidden="true" />
              {tSub("cloneButton")}
            </Button>
          ) : null}
          <Link href="/subsystems" className={buttonClassName("secondary", "sm")}>
            <Layers className="size-4" aria-hidden="true" />
            {tSub("openExplorer")}
          </Link>
        </div>
      </div>
      {subsystems.data.map((subsystem) => (
        <SubsystemCard
          key={subsystem.id}
          subsystem={subsystem}
          parentName={subsystem.parent_id ? names.get(subsystem.parent_id) : undefined}
          currentProjectId={project.id}
        />
      ))}
      <CloneBlueprintModal open={cloneOpen} defaultTargetProjectId={project.id} onClose={() => setCloneOpen(false)} />
    </div>
  );
}

function SubsystemCard({
  subsystem,
  parentName,
  currentProjectId,
}: {
  subsystem: Subsystem;
  parentName?: string;
  currentProjectId: number;
}) {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
  const tErrors = useTranslations("Errors");
  const tMember = useTranslations("Member");
  const queryClient = useQueryClient();
  const toggle = useMutation({
    mutationFn: (state: StepState) => tickStep(subsystem.id, state.step.id, !state.is_complete),
    onSuccess: () => refreshWork(queryClient),
  });
  const changeStatus = useMutation({
    mutationFn: (status: SubsystemStatus) => updateSubsystemStatus(subsystem.id, status),
    onSuccess: () => refreshWork(queryClient),
  });
  const canTickSomething = subsystem.steps.some((state) => state.can_tick);

  return (
    <article
      aria-labelledby={`subsystem-${subsystem.id}`}
      className="space-y-4 rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5"
    >
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          {parentName ? (
            <p className="text-xs text-muted">
              <bdi>{parentName}</bdi> ›
            </p>
          ) : null}
          <div className="flex flex-wrap items-center gap-2">
            <h2
              id={`subsystem-${subsystem.id}`}
              dir="auto"
              className="font-display text-xl leading-tight font-bold tracking-wide text-navy rtl:text-right"
            >
              <Link href={`/subsystems/${subsystem.id}`} className="hover:text-racing">
                {subsystem.name}
              </Link>
            </h2>
            {subsystem.project && subsystem.project.id !== currentProjectId ? (
              <Link href={`/projects/${subsystem.project.id}`}>
                <Badge tone="neutral">{t("fromPartBadge", { part: subsystem.project.name })}</Badge>
              </Link>
            ) : null}
          </div>
          <p className="text-sm text-muted">
            <DepartmentName id={subsystem.org_unit.id} name={subsystem.org_unit.name} />
          </p>
        </div>
        {subsystem.permissions.edit ? (
          // A label beside the list (wrapped, its options joined its name), and a name saying whose
          // status it is: every card has one.
          <div className="flex items-center gap-2 text-sm text-muted">
            <label htmlFor={`subsystem-status-${subsystem.id}`}>{t("subsystemStatus")}</label>
            <select
              id={`subsystem-status-${subsystem.id}`}
              aria-label={tWork("statusOf", { title: subsystem.name })}
              value={subsystem.status}
              disabled={changeStatus.isPending}
              onChange={(event) => changeStatus.mutate(event.target.value as SubsystemStatus)}
              className={smallSelectClassName}
            >
              {SUBSYSTEM_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {tWork(`subsystemStatus.${status}`)}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <SubsystemStatusBadge status={subsystem.status} />
        )}
      </header>
      {subsystem.members.length > 0 ? (
        <ul className="flex flex-wrap gap-2" aria-label={t("subsystemMembers")}>
          {subsystem.members.map(({ member, member_level }) => (
            <li key={member.id} className="flex items-center gap-2 rounded-full bg-canvas py-1 ps-1 pe-3 text-xs">
              <Avatar
                firstName={member.first_name}
                lastName={member.last_name}
                seed={member.id}
                size="sm"
                className="size-6 text-2xs"
              />
              <span className="font-medium text-ink">
                {member.first_name} {member.last_name}
              </span>
              <span className="text-muted">{tMember(`levels.${member_level}`)}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {toggle.isError ? <Alert tone="error">{errorText(toggle.error, tErrors)}</Alert> : null}
      {changeStatus.isError ? <Alert tone="error">{errorText(changeStatus.error, tErrors)}</Alert> : null}
      <LifecycleSteps
        steps={subsystem.steps}
        onToggle={canTickSomething ? (state) => toggle.mutate(state) : undefined}
        busy={toggle.isPending}
      />
    </article>
  );
}
