"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Copy, Cpu, GitFork, Layers, Plus, Search, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { tabBarClassName, tabClassName } from "@/components/ui/page-tabs";
import { useMe } from "@/features/auth/use-me";
import { useOrgUnits } from "@/features/members/use-members";
import { SubsystemStatusBadge } from "@/features/work/badges";
import { ProgressBar } from "@/features/work/lifecycle-steps";
import { useProjects } from "@/features/work/queries";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import {
  SUBSYSTEM_STATUSES,
  createSubsystem,
  type Subsystem,
  type SubsystemStatus,
  type SubsystemTreeNode,
} from "./api";
import { CloneBlueprintModal } from "./clone-blueprint-modal";
import { refreshSubsystems, useMySubsystems, useSubsystemsList, useSubsystemTree } from "./queries";

type ExplorerTab = "tree" | "flat" | "mine";

export function SubsystemsExplorer() {
  const t = useTranslations("Subsystems");
  const tWork = useTranslations("Work");
  const tErrors = useTranslations("Errors");
  const me = useMe();
  const projects = useProjects();
  const orgUnits = useOrgUnits();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<ExplorerTab>("tree");
  const [projectFilter, setProjectFilter] = useState<string>("");
  const [unitFilter, setUnitFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [search, setSearch] = useState("");
  const [includeCompleteMine, setIncludeCompleteMine] = useState(false);

  const [createOpen, setCreateOpen] = useState(false);
  const [cloneOpen, setCloneOpen] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);

  const parsedProject = projectFilter ? Number(projectFilter) : undefined;
  const parsedUnit = unitFilter ? Number(unitFilter) : undefined;

  const treeQuery = useSubsystemTree({ project: parsedProject, org_unit: parsedUnit }, tab === "tree");
  const listQuery = useSubsystemsList(
    {
      project: parsedProject,
      org_unit: parsedUnit,
      status: (statusFilter || undefined) as SubsystemStatus | undefined,
      search: search.trim() || undefined,
    },
    tab === "flat",
  );
  const mineQuery = useMySubsystems(includeCompleteMine, tab === "mine");

  const techProjects = (projects.data ?? []).filter((p) => p.project_type === "technical");
  const techUnits = (orgUnits.data ?? []).filter((u) => u.is_active && u.type === "technical_department");

  const caps = me.data?.capabilities;
  const isSysAdmin = Boolean(caps?.is_club_admin || caps?.is_system_admin);
  const canCreate = Boolean(isSysAdmin || caps?.can_manage_subsystems);
  const canClone = Boolean(isSysAdmin || (caps?.technical_team_admin_org_ids?.length ?? 0) > 0);
  const ledDeptIds = new Set(
    (me.data?.memberships ?? [])
      .filter((m) => m.end_date === null && (m.role.is_leadership || m.role.role_type === "head_of_department"))
      .map((m) => m.org_unit.id),
  );
  const adminTeamIds = new Set(caps?.technical_team_admin_org_ids ?? []);
  const creatableUnits = isSysAdmin
    ? techUnits
    : techUnits.filter(
        (u) => ledDeptIds.has(u.id) || (u.parent != null && adminTeamIds.has(u.parent)),
      );
  const creatableTeamIds = new Set(
    creatableUnits.map((u) => u.parent).filter((pid): pid is number => pid != null),
  );
  const creatableProjects = isSysAdmin
    ? techProjects
    : techProjects.filter(
        (p) =>
          p.permissions.edit ||
          adminTeamIds.has(p.org_unit.id) ||
          creatableTeamIds.has(p.org_unit.id),
      );

  // Inline create form state
  const [newName, setNewName] = useState("");
  const [newCode, setNewCode] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newProjectId, setNewProjectId] = useState("");
  const [newUnitId, setNewUnitId] = useState("");
  const [newParentId, setNewParentId] = useState("");
  const [newStatus, setNewStatus] = useState<SubsystemStatus>("planned");

  const parentCandidates = useSubsystemsList(
    newProjectId && newUnitId ? { project: Number(newProjectId), org_unit: Number(newUnitId) } : {},
    Boolean(createOpen && newProjectId && newUnitId),
  );

  const createMut = useMutation({
    mutationFn: () =>
      createSubsystem({
        name: newName.trim(),
        code: newCode.trim() || null,
        description: newDesc.trim(),
        project_id: Number(newProjectId),
        org_unit_id: Number(newUnitId),
        parent_subsystem_id: newParentId ? Number(newParentId) : null,
        status: newStatus,
      }),
    onSuccess: (created) => {
      void refreshSubsystems(queryClient);
      setCreateOpen(false);
      setNewName("");
      setNewCode("");
      setNewDesc("");
      setNewParentId("");
      setBanner(t("createdBanner", { name: created.name }));
    },
  });

  const filteredTree = (treeQuery.data ?? []).filter((node) => {
    if (!statusFilter && !search.trim()) {
      return true;
    }
    const q = search.trim().toLowerCase();
    const matchesNode = (n: SubsystemTreeNode): boolean => {
      const statusOk = !statusFilter || n.status === statusFilter;
      const textOk = !q || n.name.toLowerCase().includes(q) || (n.code ?? "").toLowerCase().includes(q);
      if (statusOk && textOk) {
        return true;
      }
      return n.children.some(matchesNode);
    };
    return matchesNode(node);
  });

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <h1 className="flex items-center gap-2 font-display text-2xl font-bold tracking-wide text-navy uppercase">
            <Cpu className="size-6 text-racing" aria-hidden="true" />
            {t("title")}
          </h1>
          <p className="max-w-2xl text-sm text-muted">{t("intro")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canClone ? (
            <Button type="button" variant="secondary" size="sm" onClick={() => setCloneOpen(true)}>
              <Copy className="size-4" aria-hidden="true" />
              {t("cloneButton")}
            </Button>
          ) : null}
          {canCreate ? (
            <Button type="button" size="sm" onClick={() => setCreateOpen((v) => !v)}>
              <Plus className="size-4" aria-hidden="true" />
              {t("newSubsystem")}
            </Button>
          ) : null}
        </div>
      </header>

      {banner ? <Alert tone="success">{banner}</Alert> : null}

      {createOpen ? (
        <Card className="space-y-4 p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-ink">{t("createTitle")}</h2>
            <Button type="button" variant="secondary" size="sm" onClick={() => setCreateOpen(false)}>
              {t("cancel")}
            </Button>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("fieldName")}</span>
              <input
                type="text"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder={t("fieldNamePlaceholder")}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              />
            </label>
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("fieldProject")}</span>
              <select
                value={newProjectId}
                onChange={(e) => {
                  setNewProjectId(e.target.value);
                  setNewParentId("");
                }}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              >
                <option value="">{t("selectProject")}</option>
                {creatableProjects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("fieldDepartment")}</span>
              <select
                value={newUnitId}
                onChange={(e) => {
                  setNewUnitId(e.target.value);
                  setNewParentId("");
                }}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              >
                <option value="">{t("selectDepartment")}</option>
                {creatableUnits.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("fieldParent")}</span>
              <select
                value={newParentId}
                onChange={(e) => setNewParentId(e.target.value)}
                disabled={!newProjectId || !newUnitId}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none disabled:opacity-60"
              >
                <option value="">{t("noParent")}</option>
                {(parentCandidates.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("fieldStatus")}</span>
              <select
                value={newStatus}
                onChange={(e) => setNewStatus(e.target.value as SubsystemStatus)}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              >
                {SUBSYSTEM_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {tWork(`subsystemStatus.${s}`)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("fieldCode")}</span>
              <input
                type="text"
                value={newCode}
                onChange={(e) => setNewCode(e.target.value)}
                placeholder="ev-hv-inverter"
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              />
            </label>
          </div>
          <label className="block space-y-1 text-sm">
            <span className="font-medium text-ink">{t("fieldDescription")}</span>
            <textarea
              rows={2}
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink focus:border-navy focus:outline-none"
            />
          </label>
          {createMut.isError ? <Alert tone="error">{errorText(createMut.error, tErrors)}</Alert> : null}
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              disabled={!newName.trim() || !newProjectId || !newUnitId}
              loading={createMut.isPending}
              onClick={() => createMut.mutate()}
            >
              {t("createSubmit")}
            </Button>
          </div>
        </Card>
      ) : null}

      <div role="tablist" aria-label={t("views")} className={tabBarClassName}>
        {(
          [
            { key: "tree", label: t("tabTree") },
            { key: "flat", label: t("tabFlat") },
            { key: "mine", label: t("tabMine") },
          ] as const
        ).map(({ key, label }) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={tabClassName(tab === key)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab !== "mine" ? (
        <div className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2 lg:grid-cols-4">
          <select
            aria-label={t("filterProject")}
            value={projectFilter}
            onChange={(e) => setProjectFilter(e.target.value)}
            className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
          >
            <option value="">{t("allProjects")}</option>
            {techProjects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select
            aria-label={t("filterDepartment")}
            value={unitFilter}
            onChange={(e) => setUnitFilter(e.target.value)}
            className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
          >
            <option value="">{t("allDepartments")}</option>
            {techUnits.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
          <select
            aria-label={t("filterStatus")}
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
          >
            <option value="">{t("allStatuses")}</option>
            {SUBSYSTEM_STATUSES.map((s) => (
              <option key={s} value={s}>
                {tWork(`subsystemStatus.${s}`)}
              </option>
            ))}
          </select>
          <div className="relative">
            <Search
              className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t("searchPlaceholder")}
              className="h-9 w-full rounded-lg border border-line bg-surface ps-9 pe-3 text-sm text-ink focus:border-navy focus:outline-none"
            />
          </div>
        </div>
      ) : (
        <label className="inline-flex items-center gap-2 text-sm text-muted">
          <input
            type="checkbox"
            checked={includeCompleteMine}
            onChange={(e) => setIncludeCompleteMine(e.target.checked)}
            className="rounded border-line"
          />
          <span>{t("includeCompleted")}</span>
        </label>
      )}

      {tab === "tree" ? (
        treeQuery.isError ? (
          <Alert tone="error">{errorText(treeQuery.error, tErrors)}</Alert>
        ) : !treeQuery.data ? (
          <LinesPlaceholder lines={6} />
        ) : filteredTree.length === 0 ? (
          <Card className="p-8 text-center text-sm text-muted">{t("empty")}</Card>
        ) : (
          <div className="space-y-3">
            {filteredTree.map((node) => (
              <TreeNodeCard key={node.id} node={node} depth={0} />
            ))}
          </div>
        )
      ) : null}

      {tab === "flat" ? (
        listQuery.isError ? (
          <Alert tone="error">{errorText(listQuery.error, tErrors)}</Alert>
        ) : !listQuery.data ? (
          <LinesPlaceholder lines={6} />
        ) : listQuery.data.length === 0 ? (
          <Card className="p-8 text-center text-sm text-muted">{t("empty")}</Card>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {listQuery.data.map((sub) => (
              <FlatSubsystemCard key={sub.id} subsystem={sub} />
            ))}
          </div>
        )
      ) : null}

      {tab === "mine" ? (
        mineQuery.isError ? (
          <Alert tone="error">{errorText(mineQuery.error, tErrors)}</Alert>
        ) : !mineQuery.data ? (
          <LinesPlaceholder lines={4} />
        ) : mineQuery.data.length === 0 ? (
          <Card className="p-8 text-center text-sm text-muted">{t("emptyMine")}</Card>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {mineQuery.data.map((sub) => (
              <FlatSubsystemCard key={sub.id} subsystem={sub} />
            ))}
          </div>
        )
      ) : null}

      <CloneBlueprintModal
        open={cloneOpen}
        defaultSourceProjectId={parsedProject}
        onClose={() => setCloneOpen(false)}
        onCloned={(count) => setBanner(t("clonedBanner", { count: String(count) }))}
      />
    </div>
  );
}

function TreeNodeCard({ node, depth }: { node: SubsystemTreeNode; depth: number }) {
  const t = useTranslations("Subsystems");
  return (
    <div className={depth > 0 ? "ms-5 border-s-2 border-line/70 ps-4" : ""}>
      <Link
        href={`/subsystems/${node.id}`}
        className="group block rounded-xl border border-line bg-surface p-4 shadow-card transition-colors hover:border-navy/50"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              {depth > 0 ? <GitFork className="size-3.5 text-muted" aria-hidden="true" /> : null}
              <h2 className="text-base font-semibold text-ink group-hover:text-navy">{node.name}</h2>
              {node.code ? (
                <span className="rounded bg-canvas px-1.5 py-0.5 font-mono text-2xs text-muted">{node.code}</span>
              ) : null}
            </div>
            <p className="text-xs text-muted">
              {node.project_name} · {node.org_unit_name}
            </p>
            {node.description ? <p className="line-clamp-2 text-xs text-muted">{node.description}</p> : null}
          </div>
          <div className="flex items-center gap-2">
            <SubsystemStatusBadge status={node.status} />
            <ChevronRight
              className="size-4 text-muted transition-transform group-hover:translate-x-0.5 rtl:rotate-180"
              aria-hidden="true"
            />
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-muted">
          <div className="min-w-44 flex-1 space-y-1">
            <div className="flex items-center justify-between">
              <span>
                {t("stepsSummary", {
                  done: String(node.completed_steps),
                  total: String(node.total_steps),
                })}
              </span>
              <span className="font-semibold text-ink">{Math.round(node.progress_pct)}%</span>
            </div>
            <ProgressBar
              done={node.completed_steps}
              total={node.total_steps}
              label={t("progressLabel", { name: node.name })}
            />
          </div>
          <span className="inline-flex items-center gap-1">
            <Users className="size-3.5" aria-hidden="true" />
            {t("membersCount", { count: node.active_members_count, shown: String(node.active_members_count) })}
          </span>
          {node.children.length > 0 ? (
            <span className="inline-flex items-center gap-1">
              <Layers className="size-3.5" aria-hidden="true" />
              {t("childrenCount", { count: node.children.length, shown: String(node.children.length) })}
            </span>
          ) : null}
        </div>
      </Link>
      {node.children.length > 0 ? (
        <div className="mt-2 space-y-2">
          {node.children.map((child) => (
            <TreeNodeCard key={child.id} node={child} depth={depth + 1} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function FlatSubsystemCard({ subsystem }: { subsystem: Subsystem }) {
  const t = useTranslations("Subsystems");
  return (
    <Link
      href={`/subsystems/${subsystem.id}`}
      className="group flex flex-col justify-between gap-3 rounded-xl border border-line bg-surface p-4 shadow-card transition-colors hover:border-navy/50"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          {subsystem.parent_subsystem_name ? (
            <p className="text-2xs text-muted">{subsystem.parent_subsystem_name} ›</p>
          ) : null}
          <h2 className="truncate text-base font-semibold text-ink group-hover:text-navy">{subsystem.name}</h2>
          <p className="text-xs text-muted">
            {subsystem.project.name} · {subsystem.org_unit.name}
          </p>
        </div>
        <SubsystemStatusBadge status={subsystem.status} />
      </div>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs text-muted">
          <span>
            {t("stepsSummary", {
              done: String(subsystem.completed_steps),
              total: String(subsystem.total_steps),
            })}
          </span>
          <span className="font-semibold text-ink">{Math.round(subsystem.progress_pct)}%</span>
        </div>
        <ProgressBar
          done={subsystem.completed_steps}
          total={subsystem.total_steps}
          label={t("progressLabel", { name: subsystem.name })}
        />
        <div className="flex items-center justify-between pt-1 text-xs text-muted">
          <span className="inline-flex items-center gap-1">
            <Users className="size-3.5" aria-hidden="true" />
            {t("membersCount", {
              count: subsystem.active_members_count,
              shown: String(subsystem.active_members_count),
            })}
          </span>
          {subsystem.children_count > 0 ? (
            <span className="inline-flex items-center gap-1">
              <Layers className="size-3.5" aria-hidden="true" />
              {t("childrenCount", {
                count: subsystem.children_count,
                shown: String(subsystem.children_count),
              })}
            </span>
          ) : null}
        </div>
      </div>
    </Link>
  );
}
