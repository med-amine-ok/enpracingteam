"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowRightLeft,
  ArrowUp,
  Check,
  History,
  Layers,
  Plus,
  RotateCcw,
  Settings2,
  ShieldCheck,
  Trash2,
  UserMinus,
  UserPlus,
  Users,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { useMembers } from "@/features/members/use-members";
import { SubsystemStatusBadge } from "@/features/work/badges";
import { ProgressBar } from "@/features/work/lifecycle-steps";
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
      <div className="mx-auto max-w-6xl space-y-4">
        <BackLink href="/subsystems">{t("backToExplorer")}</BackLink>
        <Alert tone="error">{errorText(detail.error, tErrors)}</Alert>
      </div>
    );
  }
  if (!detail.data) {
    return (
      <div className="mx-auto max-w-6xl space-y-4">
        <BackLink href="/subsystems">{t("backToExplorer")}</BackLink>
        <LinesPlaceholder lines={6} />
      </div>
    );
  }

  const sub = detail.data;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <BackLink href="/subsystems">{t("backToExplorer")}</BackLink>

      {/* Header card */}
      <Card className="space-y-4 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 space-y-1.5">
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
              <Link href={`/projects/${sub.project.id}`} className="font-medium text-navy hover:underline">
                {sub.project.name}
              </Link>
              <span>/</span>
              <span>{sub.org_unit.name}</span>
              {sub.parent_subsystem_id && sub.parent_subsystem_name ? (
                <>
                  <span>/</span>
                  <Link
                    href={`/subsystems/${sub.parent_subsystem_id}`}
                    className="font-medium text-navy hover:underline"
                  >
                    {sub.parent_subsystem_name}
                  </Link>
                </>
              ) : null}
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <h1 dir="auto" className="font-display text-2xl font-bold tracking-wide text-navy uppercase">
                {sub.name}
              </h1>
              <SubsystemStatusBadge status={sub.status} />
              {sub.code ? (
                <span className="rounded bg-canvas px-2 py-0.5 font-mono text-xs text-muted">{sub.code}</span>
              ) : null}
            </div>
            {sub.description ? <p className="max-w-3xl text-sm text-ink">{sub.description}</p> : null}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {sub.permissions.edit || sub.can_manage ? (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  const other = SUBSYSTEM_STATUSES.find((s) => s !== sub.status) ?? "active";
                  setNextStatus(other);
                  setStatusOpen((v) => !v);
                }}
              >
                {t("changeStatus")}
              </Button>
            ) : null}
            {sub.can_manage ? (
              <Button type="button" variant="secondary" size="sm" onClick={() => setDeleteConfirm((v) => !v)}>
                <Trash2 className="size-4 text-racing-strong" aria-hidden="true" />
                {t("delete")}
              </Button>
            ) : null}
          </div>
        </div>

        {/* Status change drawer */}
        {statusOpen ? (
          <div className="space-y-3 rounded-lg border border-line bg-canvas/50 p-4">
            <h2 className="text-sm font-semibold text-ink">{t("changeStatusTitle")}</h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <select
                aria-label={t("fieldStatus")}
                value={nextStatus}
                onChange={(e) => setNextStatus(e.target.value as SubsystemStatus)}
                className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              >
                {SUBSYSTEM_STATUSES.map((s) => (
                  <option key={s} value={s} disabled={s === sub.status}>
                    {tWork(`subsystemStatus.${s}`)}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={statusReason}
                onChange={(e) => setStatusReason(e.target.value)}
                placeholder={t("statusReasonPlaceholder")}
                className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none sm:col-span-2"
              />
            </div>
            {statusMut.isError ? <Alert tone="error">{errorText(statusMut.error, tErrors)}</Alert> : null}
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" size="sm" onClick={() => setStatusOpen(false)}>
                {t("cancel")}
              </Button>
              <Button
                type="button"
                size="sm"
                disabled={nextStatus === sub.status}
                loading={statusMut.isPending}
                onClick={() => statusMut.mutate()}
              >
                {t("saveStatus")}
              </Button>
            </div>
          </div>
        ) : null}

        {/* Safe delete confirmation */}
        {deleteConfirm ? (
          <div className="space-y-3 rounded-lg border border-racing/30 bg-racing/5 p-4">
            <p className="text-sm font-medium text-ink">{t("deleteConfirm", { name: sub.name })}</p>
            {deleteMut.isError ? <Alert tone="error">{errorText(deleteMut.error, tErrors)}</Alert> : null}
            <div className="flex gap-2">
              <Button type="button" size="sm" loading={deleteMut.isPending} onClick={() => deleteMut.mutate()}>
                {t("confirmDelete")}
              </Button>
              <Button type="button" variant="secondary" size="sm" onClick={() => setDeleteConfirm(false)}>
                {t("cancel")}
              </Button>
            </div>
          </div>
        ) : null}

        {/* Progress + Cross-module counts */}
        <div className="grid gap-4 border-t border-line pt-4 md:grid-cols-2">
          <div className="space-y-1.5">
            <div className="flex items-baseline justify-between text-sm">
              <span className="font-medium text-ink">
                {t("stepsSummary", {
                  done: String(sub.completed_steps),
                  total: String(sub.total_steps),
                })}
              </span>
              <span className="font-semibold text-navy">{Math.round(sub.progress_pct)}%</span>
            </div>
            <ProgressBar
              done={sub.completed_steps}
              total={sub.total_steps}
              label={t("progressLabel", { name: sub.name })}
            />
          </div>
          <dl className="grid grid-cols-3 gap-2 text-center sm:grid-cols-6">
            {(
              [
                ["children", sub.counts.children_count],
                ["deliverables", sub.counts.deliverables_count],
                ["documents", sub.counts.documents_count],
                ["parts", sub.counts.parts_count],
                ["purchases", sub.counts.purchase_requests_count],
                ["telemetry", sub.counts.telemetry_sessions_count],
              ] as const
            ).map(([key, val]) => (
              <div key={key} className="rounded-lg border border-line bg-canvas/50 p-2">
                <dt className="text-2xs text-muted">{t(`counts.${key}`)}</dt>
                <dd className="text-base font-bold text-ink">{val}</dd>
              </div>
            ))}
          </dl>
        </div>
      </Card>

      {/* Children (if parent container) */}
      {sub.children.length > 0 ? (
        <Card className="space-y-3 p-5">
          <h2 className="flex items-center gap-2 text-base font-semibold text-ink">
            <Layers className="size-4 text-racing" aria-hidden="true" />
            {t("childrenHeading")}
          </h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {sub.children.map((child) => (
              <Link
                key={child.id}
                href={`/subsystems/${child.id}`}
                className="rounded-lg border border-line bg-canvas/40 p-3 transition-colors hover:border-navy/50"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-semibold text-ink">{child.name}</span>
                  <SubsystemStatusBadge status={child.status} />
                </div>
                <div className="mt-2 space-y-1">
                  <ProgressBar
                    done={child.completed_steps}
                    total={child.total_steps}
                    label={t("progressLabel", { name: child.name })}
                  />
                  <div className="flex justify-between text-2xs text-muted">
                    <span>
                      {child.completed_steps}/{child.total_steps}
                    </span>
                    <span>{Math.round(child.progress_pct)}%</span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </Card>
      ) : null}

      {/* Lifecycle checklist + customizer */}
      <LifecycleSection
        subsystem={sub}
        config={stepsConfig.data}
        onChanged={() => void refreshSubsystems(queryClient)}
      />

      {/* Two-column lower section: Assigned Engineers + Status History */}
      <div className="grid gap-6 lg:grid-cols-2">
        <EngineersSection
          subsystem={sub}
          assignments={membersQuery.data ?? sub.active_members}
          includeInactive={includeInactiveMembers}
          onToggleIncludeInactive={setIncludeInactiveMembers}
          onChanged={() => void refreshSubsystems(queryClient)}
        />

        <Card className="space-y-4 p-5">
          <h2 className="flex items-center gap-2 text-base font-semibold text-ink">
            <History className="size-4 text-racing" aria-hidden="true" />
            {t("statusHistoryHeading")}
          </h2>
          {history.isError ? (
            <Alert tone="error">{errorText(history.error, tErrors)}</Alert>
          ) : !history.data ? (
            <LinesPlaceholder lines={4} />
          ) : history.data.length === 0 ? (
            <p className="text-sm text-muted">{t("noHistory")}</p>
          ) : (
            <ol className="space-y-3">
              {history.data.map((entry) => (
                <li key={entry.id} className="rounded-lg border border-line bg-canvas/40 p-3 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 font-medium text-ink">
                      {entry.from_status ? (
                        <>
                          <span>{tWork(`subsystemStatus.${entry.from_status}`)}</span>
                          <span aria-hidden="true">→</span>
                        </>
                      ) : null}
                      <SubsystemStatusBadge status={entry.to_status} />
                    </div>
                    <span className="rounded bg-surface px-2 py-0.5 text-2xs font-medium text-muted">
                      {t(`sources.${entry.source}`)}
                    </span>
                  </div>
                  {entry.reason ? <p className="mt-1.5 text-xs text-ink">{entry.reason}</p> : null}
                  <p className="mt-1 text-2xs text-muted">
                    {entry.changed_by_name ? `${entry.changed_by_name} · ` : ""}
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
    </div>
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

  const unusedCatalog = available.filter((s) => !draft.some((d) => d.lifecycle_step_id === s.id));

  return (
    <Card className="space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">{t("lifecycleHeading")}</h2>
          <p className="text-xs text-muted">{t("lifecycleHint")}</p>
        </div>
        {subsystem.can_configure_lifecycle ? (
          <div className="flex gap-2">
            {editMode ? (
              <Button type="button" variant="secondary" size="sm" onClick={() => setEditMode(false)}>
                {t("cancel")}
              </Button>
            ) : (
              <Button type="button" variant="secondary" size="sm" onClick={startEditing}>
                <Settings2 className="size-4" aria-hidden="true" />
                {t("configureSteps")}
              </Button>
            )}
          </div>
        ) : null}
      </div>

      {toggleMut.isError ? <Alert tone="error">{errorText(toggleMut.error, tErrors)}</Alert> : null}
      {addCustomMut.isError ? <Alert tone="error">{errorText(addCustomMut.error, tErrors)}</Alert> : null}
      {saveConfigMut.isError ? <Alert tone="error">{errorText(saveConfigMut.error, tErrors)}</Alert> : null}
      {resetDefaultMut.isError ? <Alert tone="error">{errorText(resetDefaultMut.error, tErrors)}</Alert> : null}

      {editMode ? (
        <div className="space-y-3 rounded-lg border border-line bg-canvas/50 p-4">
          <ol className="space-y-2">
            {draft.map((item, idx) => {
              const effVal = item.is_validation_step_override ?? item.default_is_validation_step;
              return (
                <li
                  key={item.lifecycle_step_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-sm"
                >
                  <div className="flex items-center gap-2">
                    <span className="grid size-6 place-items-center rounded-full bg-canvas text-xs font-semibold text-navy">
                      {idx + 1}
                    </span>
                    <span className="font-medium text-ink">{item.name}</span>
                    {item.is_custom ? (
                      <span className="rounded bg-info-soft px-1.5 py-0.5 text-2xs font-medium text-navy">
                        {t("customBadge")}
                      </span>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-2">
                    <label className="flex items-center gap-1 text-xs text-muted">
                      <input
                        type="checkbox"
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
                      className="grid size-7 place-items-center rounded border border-line text-muted hover:text-ink disabled:opacity-40"
                    >
                      <ArrowUp className="size-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={idx === draft.length - 1}
                      onClick={() => moveDraft(idx, 1)}
                      aria-label={t("moveDown")}
                      className="grid size-7 place-items-center rounded border border-line text-muted hover:text-ink disabled:opacity-40"
                    >
                      <ArrowDown className="size-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={item.is_complete || draft.length <= 1}
                      onClick={() =>
                        setDraft((prev) => prev.filter((d) => d.lifecycle_step_id !== item.lifecycle_step_id))
                      }
                      aria-label={t("removeStep")}
                      className="grid size-7 place-items-center rounded border border-line text-racing-strong hover:bg-racing/10 disabled:opacity-40"
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  </div>
                </li>
              );
            })}
          </ol>

          {unusedCatalog.length > 0 ? (
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={addStepId}
                onChange={(e) => setAddStepId(e.target.value)}
                className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              >
                <option value="">{t("addCatalogStep")}</option>
                {unusedCatalog.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <Button
                type="button"
                variant="secondary"
                size="sm"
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

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              loading={resetDefaultMut.isPending}
              onClick={() => resetDefaultMut.mutate()}
            >
              <RotateCcw className="size-3.5" aria-hidden="true" />
              {t("resetDefaultSteps")}
            </Button>
            <Button
              type="button"
              size="sm"
              loading={saveConfigMut.isPending}
              onClick={() => saveConfigMut.mutate(draft)}
            >
              {t("saveSteps")}
            </Button>
          </div>
        </div>
      ) : (
        <ol className="space-y-2">
          {rows.map((row) => (
            <li
              key={row.lifecycle_step_id}
              className={cn(
                "flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3",
                row.is_complete ? "border-success/40 bg-success-soft/40" : "border-line bg-surface",
              )}
            >
              <div className="flex min-w-0 items-center gap-3">
                <button
                  type="button"
                  disabled={toggleMut.isPending}
                  onClick={() => toggleMut.mutate({ stepId: row.lifecycle_step_id, next: !row.is_complete })}
                  aria-pressed={row.is_complete}
                  aria-label={`${row.step_order}. ${row.step_name}`}
                  className={cn(
                    "grid size-8 shrink-0 place-items-center rounded-full border text-xs font-bold transition-colors",
                    row.is_complete
                      ? "border-success bg-success text-white"
                      : row.is_validation_step
                        ? "border-navy/50 bg-info-soft text-navy hover:bg-navy hover:text-white"
                        : "border-line bg-canvas text-ink hover:border-navy",
                  )}
                >
                  {row.is_complete ? (
                    <Check className="size-4" />
                  ) : row.is_validation_step ? (
                    <ShieldCheck className="size-4" />
                  ) : (
                    row.step_order
                  )}
                </button>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium text-ink">{row.step_name}</span>
                    {row.is_validation_step ? (
                      <span className="rounded bg-info-soft px-1.5 py-0.5 text-2xs font-medium text-navy">
                        {t("validationGate")}
                      </span>
                    ) : null}
                    {row.is_custom ? (
                      <span className="rounded bg-canvas px-1.5 py-0.5 text-2xs font-medium text-muted">
                        {t("customBadge")}
                      </span>
                    ) : null}
                  </div>
                  <p className="text-xs text-muted">
                    {row.is_complete && row.completed_at
                      ? format.dateTime(new Date(row.completed_at), {
                          dateStyle: "medium",
                          timeStyle: "short",
                          numberingSystem: "latn",
                        })
                      : t("stepPending")}
                    {row.validated_by_name ? ` · ${t("signedBy", { name: row.validated_by_name })}` : ""}
                  </p>
                  {row.notes ? <p className="mt-0.5 text-xs text-ink">{row.notes}</p> : null}
                </div>
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                loading={toggleMut.isPending}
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
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
          <input
            type="text"
            value={customName}
            onChange={(e) => setCustomName(e.target.value)}
            placeholder={t("customStepPlaceholder")}
            className="h-9 min-w-52 flex-1 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
          />
          <label className="flex items-center gap-1.5 text-xs text-muted">
            <input type="checkbox" checked={customVal} onChange={(e) => setCustomVal(e.target.checked)} />
            <span>{t("validationGate")}</span>
          </label>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={!customName.trim()}
            loading={addCustomMut.isPending}
            onClick={() => addCustomMut.mutate()}
          >
            <Plus className="size-3.5" aria-hidden="true" />
            {t("addCustomStep")}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}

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
    <Card className="space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-base font-semibold text-ink">
          <Users className="size-4 text-racing" aria-hidden="true" />
          {t("engineersHeading")}
        </h2>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-xs text-muted">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(e) => onToggleIncludeInactive(e.target.checked)}
            />
            <span>{t("showPastAssignments")}</span>
          </label>
          {subsystem.can_manage ? (
            <Button type="button" variant="secondary" size="sm" onClick={() => setAssignOpen((v) => !v)}>
              <UserPlus className="size-3.5" aria-hidden="true" />
              {t("assignEngineer")}
            </Button>
          ) : null}
        </div>
      </div>

      {assignOpen ? (
        <div className="space-y-3 rounded-lg border border-line bg-canvas/50 p-3">
          <div className="grid gap-2 sm:grid-cols-2">
            <select
              aria-label={t("selectEngineer")}
              value={memberId}
              onChange={(e) => setMemberId(e.target.value)}
              className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
            >
              <option value="">{t("selectEngineer")}</option>
              {deptMembers.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.first_name} {m.last_name}
                </option>
              ))}
            </select>
            <select
              aria-label={t("fieldLevel")}
              value={level}
              onChange={(e) => setLevel(e.target.value as MemberLevel)}
              className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
            >
              {MEMBER_LEVELS.map((l) => (
                <option key={l} value={l}>
                  {tMember(`levels.${l}`)}
                </option>
              ))}
            </select>
          </div>
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("assignmentNotePlaceholder")}
            className="h-9 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
          />
          {assignMut.isError ? <Alert tone="error">{errorText(assignMut.error, tErrors)}</Alert> : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" size="sm" onClick={() => setAssignOpen(false)}>
              {t("cancel")}
            </Button>
            <Button
              type="button"
              size="sm"
              disabled={!memberId}
              loading={assignMut.isPending}
              onClick={() => assignMut.mutate()}
            >
              {t("assignSubmit")}
            </Button>
          </div>
        </div>
      ) : null}

      {transitionFor ? (
        <div className="space-y-3 rounded-lg border border-navy/30 bg-info-soft/40 p-3">
          <p className="text-sm font-semibold text-ink">
            {t("transitionTitle", {
              name: `${transitionFor.member.first_name} ${transitionFor.member.last_name}`,
            })}
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            <select
              aria-label={t("transitionTarget")}
              value={toSubId}
              onChange={(e) => setToSubId(e.target.value)}
              className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
            >
              <option value="">{t("selectTargetSubsystem")}</option>
              {(siblingSubsystems.data ?? [])
                .filter((s) => s.id !== subsystem.id)
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.project.name} — {s.name}
                  </option>
                ))}
            </select>
            <select
              aria-label={t("fieldLevel")}
              value={transLevel}
              onChange={(e) => setTransLevel(e.target.value as MemberLevel)}
              className="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
            >
              {MEMBER_LEVELS.map((l) => (
                <option key={l} value={l}>
                  {tMember(`levels.${l}`)}
                </option>
              ))}
            </select>
          </div>
          <input
            type="text"
            value={transNote}
            onChange={(e) => setTransNote(e.target.value)}
            placeholder={t("transitionNotePlaceholder")}
            className="h-9 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
          />
          {transitionMut.isError ? <Alert tone="error">{errorText(transitionMut.error, tErrors)}</Alert> : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" size="sm" onClick={() => setTransitionFor(null)}>
              {t("cancel")}
            </Button>
            <Button
              type="button"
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
        <ul className="space-y-2">
          {assignments.map((ms) => (
            <li
              key={ms.id}
              className={cn(
                "flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line p-3",
                ms.is_active ? "bg-surface" : "bg-canvas/50 opacity-75",
              )}
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <Avatar firstName={ms.member.first_name} lastName={ms.member.last_name} seed={ms.member.id} size="sm" />
                <div className="min-w-0">
                  <Link
                    href={`/members/${ms.member.id}`}
                    className="block truncate text-sm font-medium text-ink hover:text-navy hover:underline"
                  >
                    {ms.member.first_name} {ms.member.last_name}
                  </Link>
                  <p className="text-xs text-muted">
                    {tMember(`levels.${ms.member_level}`)}
                    {ms.start_date ? ` · ${ms.start_date}` : ""}
                    {ms.end_date ? ` → ${ms.end_date}` : ""}
                  </p>
                  {ms.note ? <p className="text-2xs text-muted">{ms.note}</p> : null}
                </div>
              </div>
              {subsystem.can_manage && ms.is_active ? (
                <div className="flex items-center gap-1.5">
                  <Button
                    type="button"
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
                    type="button"
                    variant="secondary"
                    size="sm"
                    loading={unassignMut.isPending}
                    onClick={() => unassignMut.mutate(ms.id)}
                  >
                    <UserMinus className="size-3.5 text-racing-strong" aria-hidden="true" />
                    {t("unassign")}
                  </Button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
