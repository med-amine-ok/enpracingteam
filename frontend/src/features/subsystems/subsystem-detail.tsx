"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowRight,
  ArrowRightLeft,
  ArrowUp,
  Check,
  Plus,
  RotateCcw,
  Settings2,
  ShieldCheck,
  Trash2,
  UserMinus,
  UserPlus,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { StatStrip } from "@/components/ui/stat-strip";
import { TextField } from "@/components/ui/text-field";
import { useMembers } from "@/features/members/use-members";
import { SubsystemStatusBadge } from "@/features/work/badges";
import { DepartmentName } from "@/features/workflow/rows";
import { Fact, SummaryCard } from "@/features/workflow/summary-card";
import { Link, useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  MEMBER_LEVELS,
  SUBSYSTEM_STATUSES,
  assignSubsystemMember,
  changeSubsystemStatus,
  createSubsystemCustomStep,
  deleteSubsystem,
  setSubsystemSteps,
  toggleSubsystemStep,
  transitionSubsystemAssignment,
  unassignSubsystemMember,
  type MemberLevel,
  type MemberSubsystem,
  type SubsystemDetail,
  type SubsystemStatus,
} from "./api";
import {
  refreshSubsystems,
  useSubsystemDetail,
  useSubsystemMembers,
  useSubsystemStatusHistory,
  useSubsystemStepsConfig,
  useSubsystemsList,
} from "./queries";
import { SubsystemName, useProgressColumns } from "./subsystem-parts";

type DraftStep = {
  lifecycle_step_id: number;
  name: string;
  is_custom: boolean;
  default_is_validation_step: boolean;
  is_validation_step_override: boolean | null;
  is_complete: boolean;
};

export function SubsystemDetailView() {
  const t = useTranslations("Subsystems");
  const tWork = useTranslations("Work");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { id } = useParams<{ id: string }>();
  const subsystemId = Number(id);

  const detail = useSubsystemDetail(subsystemId);
  const history = useSubsystemStatusHistory(subsystemId);
  const stepsConfig = useSubsystemStepsConfig(subsystemId);

  const [includeInactiveMembers, setIncludeInactiveMembers] = useState(false);
  const membersQuery = useSubsystemMembers(subsystemId, includeInactiveMembers);

  const [statusOpen, setStatusOpen] = useState(false);
  const [nextStatus, setNextStatus] = useState<SubsystemStatus>("active");
  const [statusReason, setStatusReason] = useState("");
  const [deleteConfirm, setDeleteConfirm] = useState(false);

  const statusMut = useMutation({
    mutationFn: () => changeSubsystemStatus(subsystemId, nextStatus, statusReason),
    onSuccess: () => {
      setStatusOpen(false);
      setStatusReason("");
      void refreshSubsystems(queryClient);
    },
  });

  const deleteMut = useMutation({
    mutationFn: () => deleteSubsystem(subsystemId),
    onSuccess: () => {
      void refreshSubsystems(queryClient);
      router.push("/subsystems");
    },
  });

  if (detail.isError) {
    return (
      <PageShell>
        <BackLink href="/subsystems">{t("backToExplorer")}</BackLink>
        <Alert tone="error">{errorText(detail.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!detail.data) {
    return (
      <PageShell>
        <BackLink href="/subsystems">{t("backToExplorer")}</BackLink>
        <LinesPlaceholder lines={6} />
      </PageShell>
    );
  }

  const sub = detail.data;

  return (
    <PageShell>
      <BackLink href="/subsystems">{t("backToExplorer")}</BackLink>
      <PageHeader eyebrow={t("columns.name")} title={<bdi>{sub.name}</bdi>} description={sub.description || undefined}>
        {sub.permissions.edit || sub.can_manage ? (
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              aria-expanded={statusOpen}
              onClick={() => {
                const other = SUBSYSTEM_STATUSES.find((s) => s !== sub.status) ?? "active";
                setNextStatus(other);
                setStatusOpen((v) => !v);
              }}
            >
              {t("changeStatus")}
            </Button>
            {sub.can_manage ? (
              <Button variant="secondary" aria-expanded={deleteConfirm} onClick={() => setDeleteConfirm((v) => !v)}>
                <Trash2 className="size-4" aria-hidden="true" />
                {t("delete")}
              </Button>
            ) : null}
          </div>
        ) : null}
      </PageHeader>

      {statusOpen ? (
        <Card title={t("changeStatusTitle")}>
          <div className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <SelectField
                label={t("fieldStatus")}
                value={nextStatus}
                onChange={(e) => setNextStatus(e.target.value as SubsystemStatus)}
              >
                {SUBSYSTEM_STATUSES.map((s) => (
                  <option key={s} value={s} disabled={s === sub.status}>
                    {tWork(`subsystemStatus.${s}`)}
                  </option>
                ))}
              </SelectField>
              <div className="sm:col-span-2">
                <TextField
                  label={t("reasonLabel")}
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  placeholder={t("statusReasonPlaceholder")}
                />
              </div>
            </div>
            {statusMut.isError ? <Alert tone="error">{errorText(statusMut.error, tErrors)}</Alert> : null}
            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="secondary" onClick={() => setStatusOpen(false)}>
                {t("cancel")}
              </Button>
              <Button
                disabled={nextStatus === sub.status}
                loading={statusMut.isPending}
                onClick={() => statusMut.mutate()}
              >
                {t("saveStatus")}
              </Button>
            </div>
          </div>
        </Card>
      ) : null}

      {deleteConfirm ? (
        <div className="space-y-3 rounded-lg border border-racing/30 bg-racing-soft p-4 sm:p-5">
          <p className="text-sm font-medium text-ink">{t("deleteConfirm", { name: sub.name })}</p>
          {deleteMut.isError ? <Alert tone="error">{errorText(deleteMut.error, tErrors)}</Alert> : null}
          <div className="flex flex-wrap gap-2">
            <Button size="sm" loading={deleteMut.isPending} onClick={() => deleteMut.mutate()}>
              {t("confirmDelete")}
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setDeleteConfirm(false)}>
              {t("cancel")}
            </Button>
          </div>
        </div>
      ) : null}

      <SummaryCard
        states={
          <Fact label={t("fieldStatus")}>
            <SubsystemStatusBadge status={sub.status} />
          </Fact>
        }
        progress={sub.progress_pct}
        progressLabel={t("progressLabel", { name: sub.name })}
        note={
          <p className="text-xs text-muted">
            {t("stepsSummary", { done: String(sub.completed_steps), total: String(sub.total_steps) })}
          </p>
        }
      >
        <Fact label={t("projectLabel")}>
          <Link href={`/projects/${sub.project.id}`} className="text-navy hover:text-racing hover:underline">
            <bdi>{sub.project.name}</bdi>
          </Link>
        </Fact>
        <Fact label={t("columns.department")}>
          <DepartmentName id={sub.org_unit.id} name={sub.org_unit.name} />
        </Fact>
        {sub.parent_subsystem_id && sub.parent_subsystem_name ? (
          <Fact label={t("parentLabel")}>
            <Link
              href={`/subsystems/${sub.parent_subsystem_id}`}
              className="text-navy hover:text-racing hover:underline"
            >
              <bdi>{sub.parent_subsystem_name}</bdi>
            </Link>
          </Fact>
        ) : null}
        {sub.code ? (
          <Fact label={t("codeLabel")}>
            <bdi className="font-mono">{sub.code}</bdi>
          </Fact>
        ) : null}
      </SummaryCard>

      <StatStrip
        label={t("linkedLabel")}
        className="md:[&>li]:basis-24"
        stats={(
          [
            ["children", sub.counts.children_count],
            ["deliverables", sub.counts.deliverables_count],
            ["documents", sub.counts.documents_count],
            ["parts", sub.counts.parts_count],
            ["purchases", sub.counts.purchase_requests_count],
            ["telemetry", sub.counts.telemetry_sessions_count],
          ] as const
        ).map(([key, value]) => ({ key, label: t(`counts.${key}`), value }))}
      />

      {sub.children.length > 0 ? <ChildrenSection subsystems={sub.children} /> : null}

      {/* Lifecycle checklist + customizer */}
      <LifecycleSection
        subsystem={sub}
        config={stepsConfig.data}
        onChanged={() => void refreshSubsystems(queryClient)}
      />

      {/* Two-column lower section: Assigned Engineers + Status History */}
      <div className="grid items-start gap-5 xl:grid-cols-2">
        <EngineersSection
          subsystem={sub}
          assignments={membersQuery.data ?? sub.active_members}
          includeInactive={includeInactiveMembers}
          onToggleIncludeInactive={setIncludeInactiveMembers}
          onChanged={() => void refreshSubsystems(queryClient)}
        />

        <Card title={t("statusHistoryHeading")} flush>
          {history.isError ? (
            <div className="p-4 sm:p-5">
              <Alert tone="error">{errorText(history.error, tErrors)}</Alert>
            </div>
          ) : !history.data ? (
            <div className="p-4 sm:p-5">
              <LinesPlaceholder lines={4} />
            </div>
          ) : history.data.length === 0 ? (
            <p className="p-4 text-sm text-muted sm:p-5">{t("noHistory")}</p>
          ) : (
            <ol className="divide-y divide-line">
              {history.data.map((entry) => (
                <li key={entry.id} className="space-y-1.5 px-4 py-3 text-sm sm:px-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      {entry.from_status ? (
                        <>
                          <SubsystemStatusBadge status={entry.from_status} />
                          <ArrowRight className="size-3.5 text-muted rtl:rotate-180" aria-hidden="true" />
                        </>
                      ) : null}
                      <SubsystemStatusBadge status={entry.to_status} />
                    </div>
                    <span className="text-xs text-muted">{t(`sources.${entry.source}`)}</span>
                  </div>
                  {entry.reason ? (
                    <p dir="auto" className="text-ink rtl:text-right">
                      {entry.reason}
                    </p>
                  ) : null}
                  <p className="text-xs text-muted">
                    {entry.changed_by_name ? (
                      <>
                        <bdi>{entry.changed_by_name}</bdi> ·{" "}
                      </>
                    ) : null}
                    {format.dateTime(new Date(entry.changed_at), {
                      dateStyle: "medium",
                      timeStyle: "short",
                      numberingSystem: "latn",
                    })}
                  </p>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </PageShell>
  );
}

/** The subsystems it is made of. */
function ChildrenSection({ subsystems }: { subsystems: SubsystemDetail["children"] }) {
  const t = useTranslations("Subsystems");
  const progress = useProgressColumns<SubsystemDetail["children"][number]>();
  return (
    <section className="space-y-3">
      <h2 className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
        <span className="heading-mark" aria-hidden="true" />
        {t("childrenHeading")}
      </h2>
      <DataTable
        label={t("childrenHeading")}
        columns={[
          {
            key: "name",
            header: t("columns.name"),
            className: "@3xl:min-w-56",
            cell: (row) => <SubsystemName subsystem={row} heading="h3" />,
          },
          ...progress,
        ]}
        rows={subsystems}
        rowKey={(row) => row.id}
      />
    </section>
  );
}

function LifecycleSection({
  subsystem,
  config,
  onChanged,
}: {
  subsystem: SubsystemDetail;
  config: ReturnType<typeof useSubsystemStepsConfig>["data"];
  onChanged: () => void;
}) {
  const t = useTranslations("Subsystems");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();

  const [editMode, setEditMode] = useState(false);
  const [draft, setDraft] = useState<DraftStep[]>([]);
  const [customName, setCustomName] = useState("");
  const [customVal, setCustomVal] = useState(false);
  const [addStepId, setAddStepId] = useState("");

  const toggleMut = useMutation({
    mutationFn: ({ stepId, next }: { stepId: number; next: boolean }) =>
      toggleSubsystemStep(subsystem.id, stepId, { is_complete: next }),
    onSuccess: onChanged,
  });

  const addCustomMut = useMutation({
    mutationFn: () =>
      createSubsystemCustomStep(subsystem.id, {
        name: customName.trim(),
        is_validation_step: customVal,
      }),
    onSuccess: () => {
      setCustomName("");
      setCustomVal(false);
      onChanged();
    },
  });

  const saveConfigMut = useMutation({
    mutationFn: (steps: DraftStep[]) =>
      setSubsystemSteps(subsystem.id, {
        use_default: false,
        steps: steps.map((s, idx) => ({
          lifecycle_step_id: s.lifecycle_step_id,
          step_order: idx + 1,
          is_validation_step_override: s.is_validation_step_override,
        })),
      }),
    onSuccess: () => {
      setEditMode(false);
      onChanged();
    },
  });

  const resetDefaultMut = useMutation({
    mutationFn: () => setSubsystemSteps(subsystem.id, { use_default: true }),
    onSuccess: () => {
      setEditMode(false);
      onChanged();
    },
  });

  const rows = config?.step_progress ?? subsystem.step_progress;
  const available = config?.available_steps ?? [];

  function startEditing() {
    setDraft(
      rows.map((r) => ({
        lifecycle_step_id: r.lifecycle_step_id,
        name: r.step_name,
        is_custom: r.is_custom,
        default_is_validation_step: r.default_is_validation_step,
        is_validation_step_override: r.is_validation_step_override,
        is_complete: r.is_complete,
      })),
    );
    setEditMode(true);
  }

  function moveDraft(index: number, delta: -1 | 1) {
    setDraft((prev) => {
      const target = index + delta;
      if (target < 0 || target >= prev.length) {
        return prev;
      }
      const next = [...prev];
      const [item] = next.splice(index, 1);
      next.splice(target, 0, item);
      return next;
    });
  }

  const current = rows.find((row) => !row.is_complete);
  const unusedCatalog = available.filter((s) => !draft.some((d) => d.lifecycle_step_id === s.id));

  return (
    <Card
      title={t("lifecycleHeading")}
      description={t("lifecycleHint")}
      action={
        subsystem.can_configure_lifecycle ? (
          editMode ? (
            <Button variant="secondary" size="sm" onClick={() => setEditMode(false)}>
              {t("cancel")}
            </Button>
          ) : (
            <Button variant="secondary" size="sm" onClick={startEditing}>
              <Settings2 className="size-4" aria-hidden="true" />
              {t("configureSteps")}
            </Button>
          )
        ) : undefined
      }
    >
      <div className="space-y-4">
        {toggleMut.isError ? <Alert tone="error">{errorText(toggleMut.error, tErrors)}</Alert> : null}
        {addCustomMut.isError ? <Alert tone="error">{errorText(addCustomMut.error, tErrors)}</Alert> : null}
        {saveConfigMut.isError ? <Alert tone="error">{errorText(saveConfigMut.error, tErrors)}</Alert> : null}
        {resetDefaultMut.isError ? <Alert tone="error">{errorText(resetDefaultMut.error, tErrors)}</Alert> : null}

        {editMode ? (
          <div className="space-y-4">
            <ol className="divide-y divide-line rounded-md border border-line">
              {draft.map((item, idx) => {
                const effVal = item.is_validation_step_override ?? item.default_is_validation_step;
                return (
                  <li
                    key={item.lifecycle_step_id}
                    className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-3 py-2.5 text-sm sm:px-4"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="w-5 shrink-0 text-center font-display text-lg leading-none font-bold text-navy tabular-nums">
                        {idx + 1}
                      </span>
                      <bdi className="min-w-0 font-medium break-words text-ink">{item.name}</bdi>
                      {item.is_custom ? <Badge>{t("customBadge")}</Badge> : null}
                    </div>
                    <div className="flex items-center gap-2">
                      <label className="me-2 flex items-center gap-2 text-xs text-ink">
                        <input
                          type="checkbox"
                          className="size-4 accent-navy"
                          checked={effVal}
                          onChange={(e) => {
                            const checked = e.target.checked;
                            setDraft((prev) =>
                              prev.map((d) =>
                                d.lifecycle_step_id === item.lifecycle_step_id
                                  ? {
                                      ...d,
                                      is_validation_step_override:
                                        checked === d.default_is_validation_step ? null : checked,
                                    }
                                  : d,
                              ),
                            );
                          }}
                        />
                        <span>{t("validationGate")}</span>
                      </label>
                      <button
                        type="button"
                        disabled={idx === 0}
                        onClick={() => moveDraft(idx, -1)}
                        aria-label={t("moveUp")}
                        className={iconButtonClassName}
                      >
                        <ArrowUp className="size-4" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        disabled={idx === draft.length - 1}
                        onClick={() => moveDraft(idx, 1)}
                        aria-label={t("moveDown")}
                        className={iconButtonClassName}
                      >
                        <ArrowDown className="size-4" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        disabled={item.is_complete || draft.length <= 1}
                        onClick={() =>
                          setDraft((prev) => prev.filter((d) => d.lifecycle_step_id !== item.lifecycle_step_id))
                        }
                        aria-label={t("removeStep")}
                        className={iconButtonClassName}
                      >
                        <Trash2 className="size-4" aria-hidden="true" />
                      </button>
                    </div>
                  </li>
                );
              })}
            </ol>

            {unusedCatalog.length > 0 ? (
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-0 flex-1 basis-52 sm:max-w-sm">
                  <SelectField
                    label={t("catalogLabel")}
                    value={addStepId}
                    onChange={(e) => setAddStepId(e.target.value)}
                  >
                    <option value="">{t("addCatalogStep")}</option>
                    {unusedCatalog.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </SelectField>
                </div>
                <Button
                  variant="secondary"
                  disabled={!addStepId}
                  onClick={() => {
                    const found = unusedCatalog.find((s) => String(s.id) === addStepId);
                    if (found) {
                      setDraft((prev) => [
                        ...prev,
                        {
                          lifecycle_step_id: found.id,
                          name: found.name,
                          is_custom: found.is_custom,
                          default_is_validation_step: found.is_validation_step,
                          is_validation_step_override: null,
                          is_complete: false,
                        },
                      ]);
                      setAddStepId("");
                    }
                  }}
                >
                  <Plus className="size-3.5" aria-hidden="true" />
                  {t("addStep")}
                </Button>
              </div>
            ) : null}

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4">
              <Button variant="secondary" loading={resetDefaultMut.isPending} onClick={() => resetDefaultMut.mutate()}>
                <RotateCcw className="size-3.5" aria-hidden="true" />
                {t("resetDefaultSteps")}
              </Button>
              <Button loading={saveConfigMut.isPending} onClick={() => saveConfigMut.mutate(draft)}>
                {t("saveSteps")}
              </Button>
            </div>
          </div>
        ) : (
          <ol className="divide-y divide-line rounded-md border border-line">
            {rows.map((row) => (
              <li
                key={row.lifecycle_step_id}
                className={cn(
                  "relative flex flex-wrap items-center justify-between gap-3 px-3 py-3 sm:px-4",
                  // The step under way, or the one everything waits for: a light on its edge.
                  row === current &&
                    "before:absolute before:inset-y-2 before:start-0 before:w-[3px] before:-skew-x-6 rtl:before:skew-x-6",
                  row === current && (subsystem.status === "blocked" ? "before:bg-amber" : "before:bg-progress"),
                )}
              >
                <div className="flex min-w-0 flex-1 basis-40 items-center gap-3">
                  <button
                    type="button"
                    disabled={toggleMut.isPending}
                    onClick={() => toggleMut.mutate({ stepId: row.lifecycle_step_id, next: !row.is_complete })}
                    aria-pressed={row.is_complete}
                    aria-label={`${row.step_order}. ${row.step_name}`}
                    className={cn(
                      "grid size-9 shrink-0 place-items-center rounded-md border font-display text-lg leading-none font-bold tabular-nums transition-colors",
                      row.is_complete
                        ? "border-green bg-green text-white"
                        : row.is_validation_step
                          ? "border-navy/40 bg-info-soft text-navy hover:bg-navy hover:text-white"
                          : "border-line bg-surface text-navy hover:border-navy",
                    )}
                  >
                    {row.is_complete ? (
                      <Check className="size-4" aria-hidden="true" />
                    ) : row.is_validation_step ? (
                      <ShieldCheck className="size-4" aria-hidden="true" />
                    ) : (
                      row.step_order
                    )}
                  </button>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <bdi className="text-sm font-semibold break-words text-ink">{row.step_name}</bdi>
                      {row.is_validation_step ? <Badge tone="info">{t("validationGate")}</Badge> : null}
                      {row.is_custom ? <Badge>{t("customBadge")}</Badge> : null}
                    </div>
                    <p className="mt-0.5 text-xs text-muted">
                      {row.is_complete && row.completed_at
                        ? format.dateTime(new Date(row.completed_at), {
                            dateStyle: "medium",
                            timeStyle: "short",
                            numberingSystem: "latn",
                          })
                        : t("stepPending")}
                      {row.validated_by_name ? ` · ${t("signedBy", { name: row.validated_by_name })}` : ""}
                    </p>
                    {row.notes ? (
                      <p dir="auto" className="mt-0.5 text-xs text-ink rtl:text-right">
                        {row.notes}
                      </p>
                    ) : null}
                  </div>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={toggleMut.isPending}
                  loading={toggleMut.isPending && toggleMut.variables.stepId === row.lifecycle_step_id}
                  onClick={() => toggleMut.mutate({ stepId: row.lifecycle_step_id, next: !row.is_complete })}
                >
                  {row.is_complete ? t("markIncomplete") : t("markComplete")}
                </Button>
              </li>
            ))}
          </ol>
        )}

        {/* Quick Add Custom Step form */}
        {subsystem.can_configure_lifecycle && !editMode ? (
          <div className="flex flex-wrap items-end gap-x-4 gap-y-3 border-t border-line pt-4">
            <div className="min-w-0 flex-1 basis-60">
              <TextField
                label={t("customStepLabel")}
                value={customName}
                onChange={(e) => setCustomName(e.target.value)}
                placeholder={t("customStepPlaceholder")}
              />
            </div>
            <label className="flex h-11 items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={customVal}
                onChange={(e) => setCustomVal(e.target.checked)}
                className="size-4 accent-navy"
              />
              <span>{t("validationGate")}</span>
            </label>
            <Button
              variant="secondary"
              disabled={!customName.trim()}
              loading={addCustomMut.isPending}
              onClick={() => addCustomMut.mutate()}
            >
              <Plus className="size-4" aria-hidden="true" />
              {t("addCustomStep")}
            </Button>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

const iconButtonClassName =
  "grid size-8 place-items-center rounded-md border border-line bg-surface text-muted transition-colors hover:border-navy hover:text-navy disabled:pointer-events-none disabled:opacity-40";

function EngineersSection({
  subsystem,
  assignments,
  includeInactive,
  onToggleIncludeInactive,
  onChanged,
}: {
  subsystem: SubsystemDetail;
  assignments: MemberSubsystem[];
  includeInactive: boolean;
  onToggleIncludeInactive: (val: boolean) => void;
  onChanged: () => void;
}) {
  const t = useTranslations("Subsystems");
  const tMember = useTranslations("Member");
  const tErrors = useTranslations("Errors");

  const format = useFormatter();
  const day = (date: string) =>
    format.dateTime(new Date(`${date}T12:00:00`), { dateStyle: "medium", numberingSystem: "latn" });

  const allMembers = useMembers();
  const siblingSubsystems = useSubsystemsList({ org_unit: subsystem.org_unit.id }, subsystem.can_manage);

  const [assignOpen, setAssignOpen] = useState(false);
  const [memberId, setMemberId] = useState("");
  const [level, setLevel] = useState<MemberLevel>("main");
  const [note, setNote] = useState("");

  const [transitionFor, setTransitionFor] = useState<MemberSubsystem | null>(null);
  const [toSubId, setToSubId] = useState("");
  const [transLevel, setTransLevel] = useState<MemberLevel>("main");
  const [transNote, setTransNote] = useState("");

  const deptMembers = (allMembers.data ?? []).filter((m) =>
    m.memberships.some(
      (ms) => ms.end_date === null && ms.org_unit.id === subsystem.org_unit.id && ms.role.role_type === "member",
    ),
  );

  const assignMut = useMutation({
    mutationFn: () =>
      assignSubsystemMember(subsystem.id, {
        member_id: Number(memberId),
        member_level: level,
        note: note.trim(),
      }),
    onSuccess: () => {
      setAssignOpen(false);
      setMemberId("");
      setNote("");
      onChanged();
    },
  });

  const unassignMut = useMutation({
    mutationFn: (assignmentId: number) => unassignSubsystemMember(assignmentId),
    onSuccess: onChanged,
  });

  const transitionMut = useMutation({
    mutationFn: () =>
      transitionSubsystemAssignment(transitionFor!.id, {
        to_subsystem_id: Number(toSubId),
        member_level: transLevel,
        note: transNote.trim(),
      }),
    onSuccess: () => {
      setTransitionFor(null);
      setToSubId("");
      setTransNote("");
      onChanged();
    },
  });

  return (
    <Card
      title={t("engineersHeading")}
      action={
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <label className="flex items-center gap-2 text-xs text-ink">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(e) => onToggleIncludeInactive(e.target.checked)}
              className="size-4 accent-navy"
            />
            <span>{t("showPastAssignments")}</span>
          </label>
          {subsystem.can_manage ? (
            <Button variant="secondary" size="sm" aria-expanded={assignOpen} onClick={() => setAssignOpen((v) => !v)}>
              <UserPlus className="size-4" aria-hidden="true" />
              {t("assignEngineer")}
            </Button>
          ) : null}
        </div>
      }
    >
      <div className="space-y-4">
        {assignOpen ? (
          <div className="space-y-4 rounded-md border border-line bg-canvas p-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField label={t("selectEngineer")} value={memberId} onChange={(e) => setMemberId(e.target.value)}>
                <option value="">{t("selectEngineer")}</option>
                {deptMembers.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.first_name} {m.last_name}
                  </option>
                ))}
              </SelectField>
              <SelectField
                label={t("fieldLevel")}
                value={level}
                onChange={(e) => setLevel(e.target.value as MemberLevel)}
              >
                {MEMBER_LEVELS.map((l) => (
                  <option key={l} value={l}>
                    {tMember(`levels.${l}`)}
                  </option>
                ))}
              </SelectField>
            </div>
            <TextField
              label={t("noteLabel")}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder={t("assignmentNotePlaceholder")}
            />
            {assignMut.isError ? <Alert tone="error">{errorText(assignMut.error, tErrors)}</Alert> : null}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" size="sm" onClick={() => setAssignOpen(false)}>
                {t("cancel")}
              </Button>
              <Button size="sm" disabled={!memberId} loading={assignMut.isPending} onClick={() => assignMut.mutate()}>
                {t("assignSubmit")}
              </Button>
            </div>
          </div>
        ) : null}

        {transitionFor ? (
          <div className="space-y-4 rounded-md border border-navy/30 bg-info-soft/60 p-4">
            <p className="text-sm font-semibold text-ink">
              {t("transitionTitle", {
                name: `${transitionFor.member.first_name} ${transitionFor.member.last_name}`,
              })}
            </p>
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField label={t("transitionTarget")} value={toSubId} onChange={(e) => setToSubId(e.target.value)}>
                <option value="">{t("selectTargetSubsystem")}</option>
                {(siblingSubsystems.data ?? [])
                  .filter((s) => s.id !== subsystem.id)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.project.name} — {s.name}
                    </option>
                  ))}
              </SelectField>
              <SelectField
                label={t("fieldLevel")}
                value={transLevel}
                onChange={(e) => setTransLevel(e.target.value as MemberLevel)}
              >
                {MEMBER_LEVELS.map((l) => (
                  <option key={l} value={l}>
                    {tMember(`levels.${l}`)}
                  </option>
                ))}
              </SelectField>
            </div>
            <TextField
              label={t("noteLabel")}
              value={transNote}
              onChange={(e) => setTransNote(e.target.value)}
              placeholder={t("transitionNotePlaceholder")}
            />
            {transitionMut.isError ? <Alert tone="error">{errorText(transitionMut.error, tErrors)}</Alert> : null}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" size="sm" onClick={() => setTransitionFor(null)}>
                {t("cancel")}
              </Button>
              <Button
                size="sm"
                disabled={!toSubId}
                loading={transitionMut.isPending}
                onClick={() => transitionMut.mutate()}
              >
                <ArrowRightLeft className="size-3.5" aria-hidden="true" />
                {t("transitionSubmit")}
              </Button>
            </div>
          </div>
        ) : null}

        {unassignMut.isError ? <Alert tone="error">{errorText(unassignMut.error, tErrors)}</Alert> : null}

        {assignments.length === 0 ? (
          <p className="text-sm text-muted">{t("noEngineers")}</p>
        ) : (
          <ul className="divide-y divide-line">
            {assignments.map((ms) => (
              <li
                key={ms.id}
                className={cn(
                  "flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3 first:pt-0 last:pb-0",
                  !ms.is_active && "opacity-75",
                )}
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  <Avatar
                    firstName={ms.member.first_name}
                    lastName={ms.member.last_name}
                    seed={ms.member.id}
                    size="sm"
                  />
                  <div className="min-w-0">
                    <Link
                      href={`/members/${ms.member.id}`}
                      dir="auto"
                      className="block text-sm font-semibold break-words text-navy hover:text-racing rtl:text-right"
                    >
                      {ms.member.first_name} {ms.member.last_name}
                    </Link>
                    <p className="text-xs text-muted">
                      {tMember(`levels.${ms.member_level}`)}
                      {ms.start_date ? ` · ${day(ms.start_date)}` : ""}
                      {ms.end_date ? ` – ${day(ms.end_date)}` : ""}
                    </p>
                    {ms.note ? (
                      <p className="text-xs text-muted">
                        <bdi>{ms.note}</bdi>
                      </p>
                    ) : null}
                  </div>
                </div>
                {subsystem.can_manage && ms.is_active ? (
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setTransitionFor(ms);
                        setTransLevel(ms.member_level);
                        setToSubId("");
                      }}
                    >
                      <ArrowRightLeft className="size-3.5" aria-hidden="true" />
                      {t("transition")}
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={unassignMut.isPending}
                      onClick={() => unassignMut.mutate(ms.id)}
                    >
                      <UserMinus className="size-3.5" aria-hidden="true" />
                      {t("unassign")}
                    </Button>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
