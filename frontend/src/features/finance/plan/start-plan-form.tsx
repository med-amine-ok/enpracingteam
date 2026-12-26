"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { useProjects } from "@/features/work/queries";
import { errorText } from "@/lib/error-text";
import { startPlan, type BudgetPlanSeasonList } from "./api";
import { refreshPlan } from "./queries";

/** The next season does not exist yet: it is created with its plan. */
const NEXT = "next";

/** Starts the plan of a season (club admins): empty, or with the lines of another season. */
export function StartPlanForm({
  seasons,
  initial,
  onClose,
  onStarted,
}: {
  seasons: BudgetPlanSeasonList;
  /** The season on the page: proposed when its plan can be started. */
  initial?: number;
  onClose: () => void;
  onStarted: (season: number | undefined) => void;
}) {
  const t = useTranslations("FinancePlan");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const projects = useProjects();
  const keyOf = (id: number | null) => (id === null ? NEXT : String(id));

  const [season, setSeason] = useState(() =>
    keyOf((seasons.to_start.find(({ id }) => id === initial) ?? seasons.to_start[0]).id),
  );
  const [source, setSource] = useState("");
  /** The projects chosen by hand; until then, those the server suggests for the season. */
  const [fsProject, setFsProject] = useState<string | null>(null);
  const [rovProject, setRovProject] = useState<string | null>(null);

  const target = seasons.to_start.find(({ id }) => keyOf(id) === season) ?? seasons.to_start[0];
  const sources = seasons.results.filter((row) => row.item_count > 0 && row.id !== target.id);
  const fs = fsProject ?? String(target.fs_project ?? "");
  const rov = rovProject ?? String(target.rov_project ?? "");

  const start = useMutation({
    mutationFn: () =>
      startPlan({
        season: target.id,
        copy_from: source ? Number(source) : null,
        fs_project: fs ? Number(fs) : null,
        rov_project: rov ? Number(rov) : null,
      }),
    onSuccess: async (summary) => {
      await refreshPlan(queryClient);
      onStarted(summary.season?.id);
    },
  });

  const projectOptions = (
    <>
      <option value="">{t("season.projectLater")}</option>
      {(projects.data ?? []).map((project) => (
        <option key={project.id} value={project.id}>
          {project.name}
        </option>
      ))}
    </>
  );

  return (
    <section
      aria-label={t("season.prepare")}
      className="space-y-4 rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5"
    >
      <h2 className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
        <span className="heading-mark" aria-hidden="true" />
        {t("season.prepare")}
      </h2>
      <form
        className="space-y-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          start.mutate();
        }}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("season.which")}
            value={season}
            onChange={(event) => {
              setSeason(event.target.value);
              setSource("");
              setFsProject(null);
              setRovProject(null);
            }}
          >
            {seasons.to_start.map((row) => (
              <option key={keyOf(row.id)} value={keyOf(row.id)}>
                {row.label}
              </option>
            ))}
          </SelectField>
          <SelectField label={t("season.from")} value={source} onChange={(event) => setSource(event.target.value)}>
            <option value="">{t("season.empty")}</option>
            {sources.map((row) => (
              <option key={row.id} value={row.id}>
                {t("season.copy", { season: row.label, count: row.item_count, shown: String(row.item_count) })}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("season.fsProject")}
            value={projects.data ? fs : ""}
            disabled={!projects.data}
            onChange={(event) => setFsProject(event.target.value)}
          >
            {projectOptions}
          </SelectField>
          <SelectField
            label={t("season.rovProject")}
            value={projects.data ? rov : ""}
            disabled={!projects.data}
            onChange={(event) => setRovProject(event.target.value)}
          >
            {projectOptions}
          </SelectField>
        </div>
        <div className="space-y-1 text-xs text-muted">
          <p>{t("season.projectHint")}</p>
          {source ? <p>{t("season.copyHint")}</p> : null}
        </div>
        {start.isError ? <Alert tone="error">{errorText(start.error, tErrors)}</Alert> : null}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" loading={start.isPending}>
            {t("season.create")}
          </Button>
          <Button type="button" variant="ghost" onClick={onClose}>
            {t("form.cancel")}
          </Button>
        </div>
      </form>
    </section>
  );
}
