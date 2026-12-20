"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Copy, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { useProjects } from "@/features/work/queries";
import { errorText } from "@/lib/error-text";
import { cloneSubsystemBlueprint } from "./api";
import { refreshSubsystems, useSubsystemsList } from "./queries";

type CloneBlueprintModalProps = {
  open: boolean;
  defaultSourceProjectId?: number;
  defaultTargetProjectId?: number;
  onClose: () => void;
  onCloned?: (clonedCount: number) => void;
};

export function CloneBlueprintModal({
  open,
  defaultSourceProjectId,
  defaultTargetProjectId,
  onClose,
  onCloned,
}: CloneBlueprintModalProps) {
  const t = useTranslations("Subsystems");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const projects = useProjects();

  const [sourceId, setSourceId] = useState<string>(defaultSourceProjectId ? String(defaultSourceProjectId) : "");
  const [targetId, setTargetId] = useState<string>(defaultTargetProjectId ? String(defaultTargetProjectId) : "");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [codePrefix, setCodePrefix] = useState("");
  const [includeMembers, setIncludeMembers] = useState(false);

  const techProjects = (projects.data ?? []).filter(
    (p) => p.category !== "club_project" && p.project_kind !== "technical_program",
  );
  const parsedSourceId = sourceId ? Number(sourceId) : undefined;
  const sourceSubs = useSubsystemsList(
    parsedSourceId ? { project: parsedSourceId } : {},
    Boolean(open && parsedSourceId),
  );

  const clone = useMutation({
    mutationFn: () =>
      cloneSubsystemBlueprint({
        source_project_id: Number(sourceId),
        target_project_id: Number(targetId),
        source_subsystem_ids: selectedIds.length > 0 ? selectedIds : undefined,
        include_members: includeMembers,
        code_prefix: codePrefix.trim() || null,
      }),
    onSuccess: (result) => {
      void refreshSubsystems(queryClient);
      onCloned?.(result.cloned_count);
      onClose();
    },
  });

  if (!open) {
    return null;
  }

  function toggleSubsystem(id: number) {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  }

  const canSubmit = Boolean(sourceId && targetId && sourceId !== targetId);

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-navy/50 p-4 backdrop-blur-[2px]">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="clone-blueprint-title"
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-line bg-surface p-5 shadow-2xl sm:p-6"
      >
        <div className="flex items-start justify-between gap-3 border-b border-line pb-3">
          <div>
            <h2 id="clone-blueprint-title" className="flex items-center gap-2 text-lg font-semibold text-ink">
              <Copy className="size-4 text-racing" aria-hidden="true" />
              {t("cloneTitle")}
            </h2>
            <p className="mt-0.5 text-sm text-muted">{t("cloneIntro")}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t("close")}
            className="grid size-8 place-items-center rounded-lg text-muted hover:bg-canvas hover:text-ink"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("cloneSourceProject")}</span>
              <select
                value={sourceId}
                onChange={(e) => {
                  setSourceId(e.target.value);
                  setSelectedIds([]);
                }}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              >
                <option value="">{t("selectProject")}</option>
                {techProjects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("cloneTargetProject")}</span>
              <select
                value={targetId}
                onChange={(e) => setTargetId(e.target.value)}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              >
                <option value="">{t("selectProject")}</option>
                {techProjects
                  .filter((p) => String(p.id) !== sourceId)
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
              </select>
            </label>
          </div>

          {parsedSourceId ? (
            <div className="space-y-2 rounded-lg border border-line bg-canvas/50 p-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-ink">{t("clonePickSubsystems")}</span>
                <span className="text-muted">
                  {selectedIds.length === 0
                    ? t("cloneAllSelected")
                    : t("cloneCountSelected", { count: String(selectedIds.length) })}
                </span>
              </div>
              {sourceSubs.data && sourceSubs.data.length > 0 ? (
                <ul className="grid max-h-48 gap-1.5 overflow-y-auto sm:grid-cols-2">
                  {sourceSubs.data.map((sub) => (
                    <li key={sub.id}>
                      <label className="flex cursor-pointer items-center gap-2 rounded-md border border-line/70 bg-surface px-2.5 py-1.5 text-xs hover:border-navy/40">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(sub.id)}
                          onChange={() => toggleSubsystem(sub.id)}
                          className="rounded border-line"
                        />
                        <span className="min-w-0 truncate font-medium text-ink">{sub.name}</span>
                        <span className="ms-auto shrink-0 text-2xs text-muted">{sub.org_unit.name}</span>
                      </label>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-muted">{t("cloneNoSourceSubsystems")}</p>
              )}
            </div>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1 text-sm">
              <span className="font-medium text-ink">{t("cloneCodePrefix")}</span>
              <input
                type="text"
                value={codePrefix}
                onChange={(e) => setCodePrefix(e.target.value)}
                placeholder="2028"
                maxLength={40}
                className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-navy focus:outline-none"
              />
            </label>
            <label className="flex items-center gap-2.5 pt-6 text-sm text-ink">
              <input
                type="checkbox"
                checked={includeMembers}
                onChange={(e) => setIncludeMembers(e.target.checked)}
                className="rounded border-line"
              />
              <span>{t("cloneIncludeMembers")}</span>
            </label>
          </div>

          {clone.isError ? <Alert tone="error">{errorText(clone.error, tErrors)}</Alert> : null}

          <div className="flex justify-end gap-2 border-t border-line pt-3">
            <Button type="button" variant="secondary" onClick={onClose}>
              {t("cancel")}
            </Button>
            <Button type="button" disabled={!canSubmit} loading={clone.isPending} onClick={() => clone.mutate()}>
              <Copy className="size-4" aria-hidden="true" />
              {t("cloneSubmit")}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
