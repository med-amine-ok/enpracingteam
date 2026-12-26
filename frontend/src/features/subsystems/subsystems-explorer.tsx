"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Copy, Cpu, List, Network, Plus, Search, UserRound } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { useOrgUnits } from "@/features/members/use-members";
import { useProjects } from "@/features/work/queries";
import { DepartmentName } from "@/features/workflow/rows";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  SUBSYSTEM_STATUSES,
  createSubsystem,
  type Subsystem,
  type SubsystemStatus,
  type SubsystemTreeNode,
} from "./api";
import { CloneBlueprintModal } from "./clone-blueprint-modal";
import { refreshSubsystems, useMySubsystems, useSubsystemsList, useSubsystemTree } from "./queries";
import { SubsystemName, useProgressColumns } from "./subsystem-parts";

type ExplorerTab = "tree" | "flat" | "mine";

export function SubsystemsExplorer() {
  const t = useTranslations("Subsystems");
  const tWork = useTranslations("Work");
  const tWorkflow = useTranslations("Workflow");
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
  /** The parents of the tree whose children are hidden. */
  const [closed, setClosed] = useState<Set<number>>(new Set());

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
    : techUnits.filter((u) => ledDeptIds.has(u.id) || (u.parent != null && adminTeamIds.has(u.parent)));
  const creatableTeamIds = new Set(creatableUnits.map((u) => u.parent).filter((pid): pid is number => pid != null));
  const creatableProjects = isSysAdmin
    ? techProjects
    : techProjects.filter(
        (p) => p.permissions.edit || adminTeamIds.has(p.org_unit.id) || creatableTeamIds.has(p.org_unit.id),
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

  /** Changing a filter opens the whole tree again: what it finds is never inside a closed branch. */
  function filter(change: () => void) {
    change();
    setClosed(new Set());
  }

  return (
    <PageShell>
      <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")}>
        {canClone || canCreate ? (
          <div className="flex flex-wrap items-center gap-2">
            {canClone ? (
              <Button variant="secondary" onClick={() => setCloneOpen(true)}>
                <Copy className="size-4" aria-hidden="true" />
                {t("cloneButton")}
              </Button>
            ) : null}
            {canCreate ? (
              <Button aria-expanded={createOpen} onClick={() => setCreateOpen((v) => !v)}>
                <Plus className="size-4" aria-hidden="true" />
                {t("newSubsystem")}
              </Button>
            ) : null}
          </div>
        ) : null}
      </PageHeader>

      {banner ? <Alert tone="success">{banner}</Alert> : null}

      {createOpen ? (
        <Card title={t("createTitle")}>
          <div className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <TextField
                label={t("fieldName")}
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder={t("fieldNamePlaceholder")}
              />
              <SelectField
                label={t("fieldProject")}
                value={newProjectId}
                onChange={(e) => {
                  setNewProjectId(e.target.value);
                  setNewParentId("");
                }}
              >
                <option value="">{t("selectProject")}</option>
                {creatableProjects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </SelectField>
              <SelectField
                label={t("fieldDepartment")}
                value={newUnitId}
                onChange={(e) => {
                  setNewUnitId(e.target.value);
                  setNewParentId("");
                }}
              >
                <option value="">{t("selectDepartment")}</option>
                {creatableUnits.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </SelectField>
              <SelectField
                label={t("fieldParent")}
                value={newParentId}
                onChange={(e) => setNewParentId(e.target.value)}
                disabled={!newProjectId || !newUnitId}
              >
                <option value="">{t("noParent")}</option>
                {(parentCandidates.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
              <SelectField
                label={t("fieldStatus")}
                value={newStatus}
                onChange={(e) => setNewStatus(e.target.value as SubsystemStatus)}
              >
                {SUBSYSTEM_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {tWork(`subsystemStatus.${s}`)}
                  </option>
                ))}
              </SelectField>
              <TextField
                label={t("fieldCode")}
                valueDir="ltr"
                value={newCode}
                onChange={(e) => setNewCode(e.target.value)}
                placeholder="ev-hv-inverter"
              />
            </div>
            <TextArea
              label={t("fieldDescription")}
              rows={2}
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
            />
            {createMut.isError ? <Alert tone="error">{errorText(createMut.error, tErrors)}</Alert> : null}
            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="secondary" onClick={() => setCreateOpen(false)}>
                {t("cancel")}
              </Button>
              <Button
                disabled={!newName.trim() || !newProjectId || !newUnitId}
                loading={createMut.isPending}
                onClick={() => createMut.mutate()}
              >
                {t("createSubmit")}
              </Button>
            </div>
          </div>
        </Card>
      ) : null}

      <div className="space-y-3">
        <Segmented
          tabs
          label={t("views")}
          value={tab}
          onChange={setTab}
          options={[
            { value: "tree", label: t("tabTree"), icon: <Network /> },
            { value: "flat", label: t("tabFlat"), icon: <List /> },
            { value: "mine", label: t("tabMine"), icon: <UserRound /> },
          ]}
          className="h-11"
        />
        {tab !== "mine" ? (
          <FilterBar
            label={tWorkflow("filters")}
            active={[projectFilter, unitFilter, statusFilter].filter(Boolean).length}
            search={
              <TextField
                label={t("searchLabel")}
                type="search"
                icon={<Search />}
                value={search}
                onChange={(e) => filter(() => setSearch(e.target.value))}
                placeholder={t("searchPlaceholder")}
              />
            }
          >
            <SelectField
              label={t("filterProject")}
              value={projectFilter}
              onChange={(e) => filter(() => setProjectFilter(e.target.value))}
            >
              <option value="">{t("allProjects")}</option>
              {techProjects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </SelectField>
            <SelectField
              label={t("filterDepartment")}
              value={unitFilter}
              onChange={(e) => filter(() => setUnitFilter(e.target.value))}
            >
              <option value="">{t("allDepartments")}</option>
              {techUnits.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </SelectField>
            <SelectField
              label={t("filterStatus")}
              value={statusFilter}
              onChange={(e) => filter(() => setStatusFilter(e.target.value))}
            >
              <option value="">{t("allStatuses")}</option>
              {SUBSYSTEM_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {tWork(`subsystemStatus.${s}`)}
                </option>
              ))}
            </SelectField>
          </FilterBar>
        ) : (
          <label className="flex w-fit items-center gap-2 text-sm text-ink">
            <input
              type="checkbox"
              checked={includeCompleteMine}
              onChange={(e) => setIncludeCompleteMine(e.target.checked)}
              className="size-4 accent-navy"
            />
            <span>{t("includeCompleted")}</span>
          </label>
        )}
      </div>

      {tab === "tree" ? (
        treeQuery.isError ? (
          <Alert tone="error">{errorText(treeQuery.error, tErrors)}</Alert>
        ) : !treeQuery.data ? (
          <LinesPlaceholder lines={6} />
        ) : filteredTree.length === 0 ? (
          <EmptyState icon={<Cpu />} title={t("empty")} />
        ) : (
          <SubsystemTree
            nodes={filteredTree}
            closed={closed}
            onToggle={(id) =>
              setClosed((before) => {
                const next = new Set(before);
                if (!next.delete(id)) {
                  next.add(id);
                }
                return next;
              })
            }
          />
        )
      ) : null}

      {tab === "flat" ? (
        listQuery.isError ? (
          <Alert tone="error">{errorText(listQuery.error, tErrors)}</Alert>
        ) : !listQuery.data ? (
          <LinesPlaceholder lines={6} />
        ) : listQuery.data.length === 0 ? (
          <EmptyState icon={<Cpu />} title={t("empty")} />
        ) : (
          <SubsystemList label={t("tabFlat")} subsystems={listQuery.data} />
        )
      ) : null}

      {tab === "mine" ? (
        mineQuery.isError ? (
          <Alert tone="error">{errorText(mineQuery.error, tErrors)}</Alert>
        ) : !mineQuery.data ? (
          <LinesPlaceholder lines={4} />
        ) : mineQuery.data.length === 0 ? (
          <EmptyState icon={<Cpu />} title={t("emptyMine")} />
        ) : (
          <SubsystemList label={t("tabMine")} subsystems={mineQuery.data} />
        )
      ) : null}

      <CloneBlueprintModal
        open={cloneOpen}
        defaultSourceProjectId={parsedProject}
        onClose={() => setCloneOpen(false)}
        onCloned={(count) => setBanner(t("clonedBanner", { count: String(count) }))}
      />
    </PageShell>
  );
}

type TreeRow = { node: SubsystemTreeNode; depth: number; parent?: string };

/** The branches as rows, each parent followed by its children unless it is closed. */
function rowsOf(nodes: SubsystemTreeNode[], closed: Set<number>, depth = 0, parent?: string): TreeRow[] {
  return nodes.flatMap((node) => [
    { node, depth, parent },
    ...(closed.has(node.id) ? [] : rowsOf(node.children, closed, depth + 1, node.name)),
  ]);
}

function SubsystemTree({
  nodes,
  closed,
  onToggle,
}: {
  nodes: SubsystemTreeNode[];
  closed: Set<number>;
  onToggle: (id: number) => void;
}) {
  const t = useTranslations("Subsystems");
  const progress = useProgressColumns<SubsystemTreeNode>();
  const columns: Column<TreeRow>[] = [
    {
      key: "name",
      header: t("columns.name"),
      className: "@3xl:min-w-56",
      cell: ({ node, depth, parent }) => (
        <div className="flex w-full min-w-0 items-center gap-1.5">
          {depth > 0 ? (
            <span
              className="mb-3 h-6 w-4 shrink-0 border-s border-b border-subtle"
              style={{ marginInlineStart: `${0.875 + (depth - 1) * 2.25}rem` }}
              aria-hidden="true"
            />
          ) : null}
          {node.children.length > 0 ? (
            // Above the link that covers the row.
            <button
              type="button"
              aria-expanded={!closed.has(node.id)}
              aria-label={t("toggleChildren", { name: node.name })}
              onClick={() => onToggle(node.id)}
              className="relative z-10 -ms-1.5 grid size-8 shrink-0 place-items-center rounded text-navy transition-colors hover:bg-line"
            >
              <ChevronRight
                className={cn("size-4 transition-transform", closed.has(node.id) ? "rtl:rotate-180" : "rotate-90")}
                aria-hidden="true"
              />
            </button>
          ) : null}
          <SubsystemName
            subsystem={node}
            parent={parent}
            facts={[
              <bdi key="project">{node.project_name}</bdi>,
              node.children.length > 0
                ? t("childrenCount", { count: node.children.length, shown: String(node.children.length) })
                : null,
            ]}
          />
        </div>
      ),
    },
    {
      key: "department",
      header: t("columns.department"),
      cell: ({ node }) => <DepartmentName id={node.org_unit_id} name={node.org_unit_name} />,
    },
    ...progress.map((column) => ({ ...column, cell: (row: TreeRow) => column.cell(row.node) })),
  ];
  return (
    <DataTable label={t("tabTree")} columns={columns} rows={rowsOf(nodes, closed)} rowKey={({ node }) => node.id} />
  );
}

function SubsystemList({ label, subsystems }: { label: string; subsystems: Subsystem[] }) {
  const t = useTranslations("Subsystems");
  const progress = useProgressColumns<Subsystem>((row) => row.members.map(({ member }) => member));
  const columns: Column<Subsystem>[] = [
    {
      key: "name",
      header: t("columns.name"),
      className: "@3xl:min-w-56",
      cell: (row) => (
        <SubsystemName
          subsystem={row}
          facts={[
            <bdi key="project">{row.project.name}</bdi>,
            row.parent_subsystem_name ? (
              <span key="parent">
                <span className="sr-only">{t("parentLabel")} : </span>
                <span aria-hidden="true">↳ </span>
                <bdi>{row.parent_subsystem_name}</bdi>
              </span>
            ) : null,
            row.children_count > 0
              ? t("childrenCount", { count: row.children_count, shown: String(row.children_count) })
              : null,
          ]}
        />
      ),
    },
    {
      key: "department",
      header: t("columns.department"),
      cell: (row) => <DepartmentName id={row.org_unit.id} name={row.org_unit.name} />,
    },
    ...progress,
  ];
  return <DataTable label={label} columns={columns} rows={subsystems} rowKey={(row) => row.id} />;
}
