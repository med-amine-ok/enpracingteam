"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Copy, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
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

  const techProjects = (projects.data ?? []).filter((p) => p.project_type === "technical");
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
    <div className="fixed inset-0 z-50 grid place-items-center bg-navy-950/60 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="clone-blueprint-title"
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg bg-surface p-5 shadow-card sm:p-6"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="clone-blueprint-title" className="heading text-xl leading-tight font-bold tracking-wide text-navy">
              {t("cloneTitle")}
            </h2>
            <p className="mt-1 text-sm text-muted">{t("cloneIntro")}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t("close")}
            className="grid size-8 shrink-0 place-items-center rounded text-muted hover:bg-canvas hover:text-ink"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField
              label={t("cloneSourceProject")}
              value={sourceId}
              onChange={(e) => {
                setSourceId(e.target.value);
                setSelectedIds([]);
              }}
            >
              <option value="">{t("selectProject")}</option>
              {techProjects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </SelectField>

            <SelectField label={t("cloneTargetProject")} value={targetId} onChange={(e) => setTargetId(e.target.value)}>
              <option value="">{t("selectProject")}</option>
              {techProjects
                .filter((p) => String(p.id) !== sourceId)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
            </SelectField>
          </div>

          {parsedSourceId ? (
            <div className="space-y-3 rounded-md border border-line bg-canvas p-4">
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-sm">
                <span className="font-semibold text-ink">{t("clonePickSubsystems")}</span>
                <span className="text-xs text-muted">
                  {selectedIds.length === 0
                    ? t("cloneAllSelected")
                    : t("cloneCountSelected", { count: String(selectedIds.length) })}
                </span>
              </div>
              {sourceSubs.data && sourceSubs.data.length > 0 ? (
                <ul className="grid max-h-56 gap-2 overflow-y-auto sm:grid-cols-2">
                  {sourceSubs.data.map((sub) => (
                    <li key={sub.id}>
                      <label className="flex cursor-pointer items-center gap-2 rounded-md border border-line bg-surface px-3 py-2 text-sm hover:border-navy/40">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(sub.id)}
                          onChange={() => toggleSubsystem(sub.id)}
                          className="size-4 shrink-0 accent-navy"
                        />
                        <span className="min-w-0">
                          <bdi className="block font-medium break-words text-ink rtl:text-right">{sub.name}</bdi>
                          <bdi className="block text-xs text-muted rtl:text-right">{sub.org_unit.name}</bdi>
                        </span>
                      </label>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted">{t("cloneNoSourceSubsystems")}</p>
              )}
            </div>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <TextField
              label={t("cloneCodePrefix")}
              valueDir="ltr"
              value={codePrefix}
              onChange={(e) => setCodePrefix(e.target.value)}
              placeholder="2028"
              maxLength={40}
            />
            <label className="flex items-center gap-2.5 text-sm text-ink sm:pt-7">
              <input
                type="checkbox"
                checked={includeMembers}
                onChange={(e) => setIncludeMembers(e.target.checked)}
                className="size-4 shrink-0 accent-navy"
              />
              <span>{t("cloneIncludeMembers")}</span>
            </label>
          </div>

          {clone.isError ? <Alert tone="error">{errorText(clone.error, tErrors)}</Alert> : null}

          <div className="flex flex-wrap justify-end gap-2 border-t border-line pt-4">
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
