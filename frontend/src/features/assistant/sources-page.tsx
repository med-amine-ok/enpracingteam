"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileStack, FileUp, RotateCcw, Trash2 } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useId, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useOrgUnits } from "@/features/members/use-members";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import {
  ACCEPTED_SOURCES,
  SOURCE_VISIBILITIES,
  addSource,
  deleteSource,
  rereadSource,
  type Source,
  type SourceStatus,
  type SourceVisibility,
} from "./api";
import { AssistantTabs, seasonName } from "./assistant-page";
import { refreshAssistant, useAssistantRights, useSources } from "./queries";

const TONES: Record<SourceStatus, BadgeTone> = { reading: "info", ready: "success", failed: "danger" };

/** The Executive Bureau's window: the files the assistant answers from, read as soon as they are dropped. */
export function AssistantSourcesPage() {
  const t = useTranslations("Assistant");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const rights = useAssistantRights();
  const allowed = Boolean(rights.data?.manage_sources);
  const sources = useSources(allowed);

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.execution")} title={t("title")} description={t("sourcesIntro")} />
      <AssistantTabs current="sources" />
      {rights.isError ? <Alert tone="error">{errorText(rights.error, tErrors)}</Alert> : null}
      {rights.data && !allowed ? <Alert tone="info">{t("sourcesForbidden")}</Alert> : null}
      {allowed ? (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
          <AddSource />
          <Card flush title={t("sourcesTitle")}>
            {sources.isError ? (
              <div className="p-4 sm:p-5">
                <Alert tone="error">{errorText(sources.error, tErrors)}</Alert>
              </div>
            ) : !sources.data ? (
              <div className="p-4 sm:p-5">
                <LinesPlaceholder lines={3} />
              </div>
            ) : sources.data.length === 0 ? (
              <EmptyState icon={<FileStack />} title={t("noSources")} className="border-0" />
            ) : (
              <ul className="divide-y divide-line">
                {sources.data.map((source) => (
                  <SourceRow key={source.id} source={source} />
                ))}
              </ul>
            )}
          </Card>
        </div>
      ) : null}
    </PageShell>
  );
}

function AddSource() {
  const t = useTranslations("Assistant");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const fileId = useId();
  // Drawn once the rights are known, in the browser: "today" is never frozen at build time.
  const today = clubToday(new Date());
  const [year, month] = today.split("-").map(Number);
  const current = month >= 9 ? year : year - 1;
  const units = useOrgUnits();
  const [title, setTitle] = useState("");
  const [season, setSeason] = useState(String(current));
  const [visibility, setVisibility] = useState<SourceVisibility>("public");
  const [orgUnitId, setOrgUnitId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const activeUnits = (units.data ?? []).filter((u) => u.is_active && u.type !== "root" && u.type !== "governing_body");
  const needsUnit = visibility === "team";
  const add = useMutation({
    mutationFn: () =>
      addSource({
        title: title.trim(),
        season: Number(season),
        visibility,
        org_unit_id: needsUnit && orgUnitId ? Number(orgUnitId) : null,
        file: file!,
      }),
    onSuccess: async () => {
      setTitle("");
      setVisibility("public");
      setOrgUnitId("");
      setFile(null);
      setInputKey((key) => key + 1);
      await refreshAssistant(queryClient);
    },
  });

  return (
    <Card title={t("addTitle")} description={t("addIntro")}>
      <form
        className="space-y-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (title.trim() && file && (!needsUnit || orgUnitId)) {
            add.mutate();
          }
        }}
      >
        {add.isError ? <Alert tone="error">{errorText(add.error, tErrors)}</Alert> : null}
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-1">
          <TextField
            label={t("sourceTitle")}
            maxLength={255}
            placeholder={t("sourceTitlePlaceholder")}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
          <SelectField label={t("season")} value={season} onChange={(event) => setSeason(event.target.value)}>
            {[current + 1, current, current - 1, current - 2, current - 3].map((value) => (
              <option key={value} value={value}>
                {seasonName(value)}
              </option>
            ))}
          </SelectField>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-1">
          <SelectField
            label={t("visibilityLabel")}
            value={visibility}
            onChange={(event) => {
              const next = event.target.value as SourceVisibility;
              setVisibility(next);
              if (next !== "team") {
                setOrgUnitId("");
              }
            }}
          >
            {SOURCE_VISIBILITIES.map((value) => (
              <option key={value} value={value}>
                {t(`visibility.${value}`)}
              </option>
            ))}
          </SelectField>
          {needsUnit ? (
            <SelectField
              label={t("orgUnitLabel")}
              value={orgUnitId}
              onChange={(event) => setOrgUnitId(event.target.value)}
            >
              <option value="">{t("chooseOrgUnit")}</option>
              {activeUnits.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                </option>
              ))}
            </SelectField>
          ) : null}
        </div>
        <div className="space-y-1.5">
          <label htmlFor={fileId} className="block text-sm font-semibold text-ink">
            {t("fileLabel")}
          </label>
          <input
            key={inputKey}
            id={fileId}
            type="file"
            aria-required="true"
            accept={ACCEPTED_SOURCES}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            className="block w-full rounded-md border border-dashed border-line bg-canvas p-2.5 text-sm text-ink file:me-3 file:cursor-pointer file:rounded-md file:border file:border-solid file:border-line file:bg-surface file:px-3 file:py-1.5 file:text-sm file:font-semibold"
          />
          <p className="text-xs text-muted">{t("fileHint")}</p>
        </div>
        <Button type="submit" loading={add.isPending} disabled={!title.trim() || !file || (needsUnit && !orgUnitId)}>
          <FileUp className="size-4" aria-hidden="true" />
          {t("addSource")}
        </Button>
      </form>
    </Card>
  );
}

function SourceRow({ source }: { source: Source }) {
  const t = useTranslations("Assistant");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const queryClient = useQueryClient();
  const [confirm, setConfirm] = useState(false);
  const change = useMutation({
    mutationFn: async (action: "reread" | "delete") => {
      if (action === "reread") {
        await rereadSource(source.id);
      } else {
        await deleteSource(source.id);
      }
    },
    onSuccess: async () => {
      setConfirm(false);
      await refreshAssistant(queryClient);
    },
  });
  const date = format.dateTime(new Date(source.created_at), { dateStyle: "medium", numberingSystem: "latn" });

  return (
    <li className="space-y-2.5 px-4 py-4 sm:px-5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1.5">
        <span dir="auto" className="min-w-0 flex-1 basis-56 font-semibold break-words text-navy rtl:text-right">
          {source.title}
        </span>
        <Badge tone={TONES[source.status]}>{t(`status.${source.status}`)}</Badge>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="neutral">{seasonName(source.season)}</Badge>
        <Badge
          tone={source.visibility === "public" ? "neutral" : "info"}
          className="max-w-full shrink whitespace-normal"
        >
          {t(`visibility.${source.visibility}`)}
          {source.org_unit ? ` · ${source.org_unit.name}` : ""}
        </Badge>
      </div>
      <p className="text-xs break-words text-muted">
        <bdi>{source.file_name}</bdi>
        {" · "}
        {t("addedBy", { name: `${source.uploaded_by.first_name} ${source.uploaded_by.last_name}`, date })}
        {source.status === "ready" ? ` · ${t("readCounts", { pages: source.pages, passages: source.passages })}` : ""}
      </p>
      {/* Why it failed, or the pages left out of a source read (a scanned page whose picture could not be read). */}
      {source.status !== "reading" && source.error ? (
        <Alert tone="warning">
          <bdi>{source.error}</bdi>
        </Alert>
      ) : null}
      {change.isError ? <Alert tone="error">{errorText(change.error, tErrors)}</Alert> : null}
      {confirm ? (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-racing/30 bg-racing-soft p-3">
          <p className="min-w-0 flex-1 basis-56 text-sm text-ink">{t("deleteWarning")}</p>
          <Button size="sm" onClick={() => change.mutate("delete")} loading={change.isPending}>
            {t("yesDelete")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setConfirm(false)}>
            {t("cancel")}
          </Button>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {source.status !== "reading" ? (
            <Button size="sm" variant="secondary" onClick={() => change.mutate("reread")} loading={change.isPending}>
              <RotateCcw className="size-4" aria-hidden="true" />
              {t("reread")}
            </Button>
          ) : null}
          <Button size="sm" variant="ghost" onClick={() => setConfirm(true)}>
            <Trash2 className="size-4" aria-hidden="true" />
            {t("delete")}
          </Button>
        </div>
      )}
    </li>
  );
}
