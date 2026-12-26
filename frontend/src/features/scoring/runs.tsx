"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Megaphone, Play } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { useSeasons, useWorkMe } from "@/features/workflow/queries";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { publishRun, startRun, type Run } from "./api";
import { refreshScoring, useRunFormulaOptions, useRuns } from "./queries";
import {
  NothingHere,
  PanelPlaceholder,
  PublishedBadge,
  QueryFailure,
  RunStatusBadge,
  ScoringGate,
  ScoringHeader,
  SeasonSelect,
  memberName,
  useScoringRights,
  useWhen,
} from "./scoring-parts";

/** The calculation runs (guide §14.4); the publication admins run and publish them. */
export function RunsPage() {
  return (
    <ScoringGate require="publish">
      <Runs />
    </ScoringGate>
  );
}

function Runs() {
  const t = useTranslations("Scoring");
  const rights = useScoringRights();
  const [season, setSeason] = useState<number | null>(null);
  const [starting, setStarting] = useState(false);
  const runs = useRuns(season);

  if (runs.isError) {
    return <QueryFailure error={runs.error} />;
  }
  return (
    <PageShell>
      <ScoringHeader current="runs" title={t("runs.title")} description={t("runs.intro")}>
        {rights.publish && !starting ? (
          <Button onClick={() => setStarting(true)}>
            <Play className="size-4" aria-hidden="true" />
            {t("runs.start")}
          </Button>
        ) : null}
      </ScoringHeader>
      {rights.publish && starting ? <StartRunForm onClose={() => setStarting(false)} /> : null}
      <div className="w-full sm:w-64">
        <SeasonSelect value={season} onChange={setSeason} allowAll />
      </div>
      {!runs.data ? (
        <PanelPlaceholder />
      ) : (
        <Card flush title={t("runs.listTitle")}>
          {runs.data.length === 0 ? (
            <NothingHere>{t("runs.empty")}</NothingHere>
          ) : (
            <RunsTable rows={runs.data} publish={rights.publish} />
          )}
        </Card>
      )}
    </PageShell>
  );
}

function RunsTable({ rows, publish }: { rows: Run[]; publish: boolean }) {
  const t = useTranslations("Scoring");
  const when = useWhen();
  const columns: Column<Run>[] = [
    {
      key: "id",
      header: t("runs.id"),
      cell: (run) => (
        <Link
          href={`/scoring/runs/${run.id}`}
          className="font-display text-lg font-bold text-navy tabular-nums hover:text-racing"
        >
          #{run.id}
        </Link>
      ),
    },
    {
      key: "time",
      header: t("runs.time"),
      cell: (run) => (
        <span className="@max-3xl:text-end">
          {when.dateTime(run.triggered_at)}
          <span className="block text-xs text-muted">
            <bdi>{memberName(run.triggered_by)}</bdi>
          </span>
        </span>
      ),
    },
    {
      key: "season",
      header: t("season"),
      className: "@3xl:whitespace-nowrap",
      cell: (run) => <bdi>{run.season_label}</bdi>,
    },
    { key: "formula", header: t("formulas.code"), cell: (run) => <bdi>{run.formula_version}</bdi> },
    { key: "records", header: t("runs.records"), numeric: true, cell: (run) => run.records_processed ?? 0 },
    { key: "warnings", header: t("runs.warnings"), numeric: true, cell: (run) => run.warnings_count ?? 0 },
    {
      key: "errors",
      header: t("runs.errors"),
      numeric: true,
      cell: (run) => <span className={run.errors_count ? "text-racing" : undefined}>{run.errors_count ?? 0}</span>,
    },
    { key: "status", header: t("runs.status"), cell: (run) => <RunStatusBadge status={run.status} /> },
    {
      key: "publication",
      header: t("runs.publication"),
      cell: (run) => (
        <span className="@max-3xl:text-end">
          <PublishedBadge published={run.is_published} />
          {run.is_published && run.published_at ? (
            <span className="mt-1 block text-xs text-muted">{when.dateTime(run.published_at)}</span>
          ) : null}
        </span>
      ),
    },
    ...(publish
      ? [
          {
            key: "actions",
            header: t("runs.actions"),
            hiddenHeader: true,
            className: "@3xl:text-end",
            cell: (run: Run) => <PublishControl run={run} />,
          },
        ]
      : []),
  ];
  return (
    <DataTable
      label={t("runs.listTitle")}
      columns={columns}
      rows={rows}
      rowKey={(run) => run.id}
      className="rounded-none border-0 shadow-none"
    />
  );
}

/** Scoring starts with the 2026–2027 season: the backend refuses a calculation for an earlier one. */
const FIRST_SCORED_YEAR = 2026;

/** "Run a calculation": a season, the current formula unless another is chosen, notes (publication admins). */
function StartRunForm({ onClose }: { onClose: () => void }) {
  const t = useTranslations("Scoring");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const me = useWorkMe();
  const seasons = useSeasons();
  const formulas = useRunFormulaOptions();
  const [season, setSeason] = useState<string>(
    me.data?.current_season && me.data.current_season.year >= FIRST_SCORED_YEAR
      ? String(me.data.current_season.id)
      : "",
  );
  const [formula, setFormula] = useState("");
  const [notes, setNotes] = useState("");
  const [done, setDone] = useState<Run | null>(null);
  const start = useMutation({
    mutationFn: () =>
      startRun({ season: Number(season), notes, ...(formula ? { formula_version: Number(formula) } : {}) }),
    onSuccess: async (run) => {
      setDone(run);
      await refreshScoring(queryClient);
    },
  });

  return (
    <Card title={t("runs.startTitle")} description={t("runs.startIntro")}>
      <form
        className="space-y-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (season && !start.isPending) {
            start.mutate();
          }
        }}
      >
        {start.isError ? <Alert tone="error">{errorText(start.error, tErrors)}</Alert> : null}
        {done ? (
          <Alert tone={done.status === "failed" ? "error" : "success"}>
            {t("runs.started", { id: done.id })}{" "}
            <Link href={`/scoring/runs/${done.id}`} className="underline">
              {t("runs.open")}
            </Link>
          </Alert>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField label={t("season")} required value={season} onChange={(event) => setSeason(event.target.value)}>
            <option value="">{t("runs.chooseSeason")}</option>
            {(seasons.data ?? [])
              .filter((item) => item.year >= FIRST_SCORED_YEAR)
              .map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
          </SelectField>
          <SelectField label={t("formula")} value={formula} onChange={(event) => setFormula(event.target.value)}>
            <option value="">{t("runs.currentFormula")}</option>
            {(formulas.data ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.code}
                {item.is_current ? ` (${t("formulas.current")})` : ""}
              </option>
            ))}
          </SelectField>
        </div>
        <p className="text-xs text-muted">{t("runs.seasonRule")}</p>
        <TextArea label={t("runs.notes")} value={notes} rows={2} onChange={(event) => setNotes(event.target.value)} />
        <div className="flex flex-wrap gap-3">
          <Button type="submit" loading={start.isPending} disabled={!season}>
            <Play className="size-4" aria-hidden="true" />
            {t("runs.confirmStart")}
          </Button>
          <Button variant="ghost" onClick={onClose} disabled={start.isPending}>
            {t("cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}

/** "Publish" on a completed, unpublished run, after a confirmation (guide §17). */
export function PublishControl({ run }: { run: Run }) {
  const t = useTranslations("Scoring");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const [reason, setReason] = useState("");
  const publish = useMutation({
    mutationFn: () => publishRun(run.id, reason.trim()),
    onSuccess: async () => {
      setConfirming(false);
      await refreshScoring(queryClient);
    },
  });
  if (run.status !== "completed" || run.is_published) {
    return null;
  }
  if (!confirming) {
    return (
      <Button size="sm" variant="secondary" onClick={() => setConfirming(true)}>
        <Megaphone className="size-4" aria-hidden="true" />
        {t("runs.publish")}
      </Button>
    );
  }
  return (
    <div
      role="dialog"
      aria-label={t("runs.publishTitle", { id: run.id })}
      className="w-full space-y-3 rounded-md border border-line bg-canvas p-3 text-start whitespace-normal sm:w-72"
    >
      <p className="text-sm text-ink">{t("runs.publishConfirm", { id: run.id, season: run.season_label })}</p>
      <TextArea
        label={t("runs.publishReason")}
        value={reason}
        rows={2}
        onChange={(event) => setReason(event.target.value)}
      />
      {publish.isError ? <Alert tone="error">{errorText(publish.error, tErrors)}</Alert> : null}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" onClick={() => publish.mutate()} loading={publish.isPending} autoFocus>
          {t("runs.confirmPublish")}
        </Button>
        <Button size="sm" variant="ghost" onClick={() => setConfirming(false)} disabled={publish.isPending}>
          {t("cancel")}
        </Button>
      </div>
    </div>
  );
}
