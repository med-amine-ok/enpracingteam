"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download, ExternalLink, Pencil, Plus, Trash2 } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { UnitMark } from "@/components/ui/unit-mark";
import { useUnitLivery } from "@/features/members/use-members";
import { Link, useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { safeWebUrl } from "@/lib/links";
import { cn } from "@/lib/utils";
import {
  CATEGORIES,
  DOCUMENT_TYPES,
  addVersion,
  deleteDocument,
  downloadVersion,
  isWebLink,
  updateDocument,
  type DocumentDetail,
  type DocumentType,
  type DocumentVersion,
  type KnowledgeCategory,
} from "./api";
import { seasonName, useSize } from "./document-parts";
import { documentKeys, refreshDocuments, useDocument } from "./queries";

/** A document: its current version (a Drive link, or a file uploaded before to download), its versions, its
 * information. */
export function DocumentView() {
  const tErrors = useTranslations("Errors");
  const t = useTranslations("Documents");
  const { id } = useParams<{ id: string }>();
  const document = useDocument(Number(id));

  if (document.isError) {
    return (
      <PageShell>
        <BackLink href="/documents">{t("title")}</BackLink>
        <Alert tone="error">{errorText(document.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!document.data) {
    return (
      <PageShell>
        <BackLink href="/documents">{t("title")}</BackLink>
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      </PageShell>
    );
  }
  return (
    <PageShell>
      <BackLink href="/documents">{t("title")}</BackLink>
      <Summary document={document.data} />
      <Versions document={document.data} />
    </PageShell>
  );
}

function Summary({ document }: { document: DocumentDetail }) {
  const t = useTranslations("Documents");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const size = useSize();
  const router = useRouter();
  const liveryOf = useUnitLivery();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const current = document.current_version;
  const download = useMutation({ mutationFn: (version: DocumentVersion) => downloadVersion(document.id, version) });
  const remove = useMutation({
    mutationFn: () => deleteDocument(document.id),
    onSuccess: async () => {
      router.replace("/documents");
      await refreshDocuments(queryClient);
    },
  });
  const error = download.error ?? remove.error;
  const unit = document.org_unit;
  const under = [document.project?.name, document.subsystem?.name].filter(Boolean).join(" · ");

  if (editing) {
    return (
      <Card title={t("editTitle")}>
        <EditDocument document={document} onDone={() => setEditing(false)} />
      </Card>
    );
  }
  return (
    <>
      <PageHeader
        eyebrow={t("title")}
        title={
          <span dir="auto" className="block break-words rtl:text-right">
            {document.title}
          </span>
        }
      >
        <div className="flex flex-wrap items-center gap-2">
          {document.permissions.delete ? (
            confirmDelete ? (
              <>
                <Button onClick={() => remove.mutate()} loading={remove.isPending} autoFocus>
                  {t("confirmDelete")}
                </Button>
                <Button variant="ghost" onClick={() => setConfirmDelete(false)}>
                  {t("cancel")}
                </Button>
              </>
            ) : (
              <Button variant="ghost" onClick={() => setConfirmDelete(true)}>
                <Trash2 className="size-4" aria-hidden="true" />
                {t("delete")}
              </Button>
            )
          ) : null}
          {document.permissions.edit ? (
            <Button variant="secondary" onClick={() => setEditing(true)}>
              <Pencil className="size-4" aria-hidden="true" />
              {t("edit")}
            </Button>
          ) : null}
          {current?.link ? (
            <a
              href={safeWebUrl(current.link) ?? undefined}
              target="_blank"
              rel="noopener noreferrer"
              className={cn(buttonClassName(), "max-sm:order-first")}
            >
              <ExternalLink className="size-4" aria-hidden="true" />
              {t("openLink")}
            </a>
          ) : current?.has_file ? (
            <Button
              className="max-sm:order-first"
              onClick={() => download.mutate(current)}
              loading={download.isPending}
            >
              <Download className="size-4" aria-hidden="true" />
              {t("download")}
            </Button>
          ) : null}
        </div>
      </PageHeader>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="info">{t(`type.${document.type}`)}</Badge>
        {document.category ? <Badge tone="neutral">{t(`category.${document.category}`)}</Badge> : null}
      </div>
      {error ? <Alert tone="error">{errorText(error, tErrors)}</Alert> : null}
      <section className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
        {document.description ? (
          <p
            dir="auto"
            className="border-b border-line px-4 py-4 text-sm break-words whitespace-pre-line text-ink sm:px-5 rtl:text-right"
          >
            {document.description}
          </p>
        ) : null}
        <dl className="grid gap-px bg-line text-sm sm:grid-cols-2 xl:grid-cols-4">
          <Detail label={t("placeLabel")}>
            {unit ? (
              <UnitMark color={liveryOf(unit.code, unit.type).color}>{unit.name}</UnitMark>
            ) : under ? null : (
              t("wholeTeam")
            )}
            {under ? <bdi className="block text-muted">{under}</bdi> : null}
          </Detail>
          {document.sponsor ? (
            <Detail label={t("sponsorLabel")}>
              <Link
                href={`/finance/sponsors/${document.sponsor.id}`}
                className="underline-offset-2 hover:text-racing hover:underline"
              >
                <bdi>{document.sponsor.name}</bdi>
              </Link>
            </Detail>
          ) : null}
          <Detail label={t("seasonLabel")}>
            <bdi>{seasonName(document.season)}</bdi>
          </Detail>
          <Detail label={t("authorLabel")}>
            <bdi>
              {document.uploaded_by.first_name} {document.uploaded_by.last_name}
            </bdi>
          </Detail>
          {current ? (
            <Detail label={t("currentLabel")}>
              {t(current.has_file ? "currentVersionFile" : "currentVersion", {
                number: String(current.number),
                date: format.dateTime(new Date(current.uploaded_at), { dateStyle: "medium", numberingSystem: "latn" }),
                size: size(current.size),
              })}
            </Detail>
          ) : null}
        </dl>
      </section>
    </>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 space-y-1 bg-surface px-4 py-3.5 sm:px-5">
      <dt className="eyebrow">{label}</dt>
      <dd className="font-medium break-words text-ink">{children}</dd>
    </div>
  );
}

function EditDocument({ document, onDone }: { document: DocumentDetail; onDone: () => void }) {
  const t = useTranslations("Documents");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [title, setTitle] = useState(document.title);
  const [type, setType] = useState<DocumentType>(document.type);
  const [category, setCategory] = useState<KnowledgeCategory | "">(document.category);
  const [description, setDescription] = useState(document.description);
  const [season, setSeason] = useState(String(document.season));
  // Around its season: a file is moved to the season before or after, rarely further.
  const seasons = [3, 2, 1, 0, -1, -2, -3].map((shift) => document.season + shift);
  const save = useMutation({
    mutationFn: () =>
      updateDocument(document.id, { title: title.trim(), type, category, description, season: Number(season) }),
    onSuccess: async (saved) => {
      queryClient.setQueryData(documentKeys.detail(document.id), saved);
      onDone();
      await refreshDocuments(queryClient);
    },
  });
  return (
    <form
      className="space-y-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <TextField label={t("titleLabel")} required value={title} onChange={(event) => setTitle(event.target.value)} />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label={t("typeLabel")}
          value={type}
          onChange={(event) => setType(event.target.value as DocumentType)}
        >
          {DOCUMENT_TYPES.map((value) => (
            <option key={value} value={value}>
              {t(`type.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("categoryLabel")}
          value={category}
          onChange={(event) => setCategory(event.target.value as KnowledgeCategory | "")}
        >
          <option value="">{t("noCategory")}</option>
          {CATEGORIES.map((value) => (
            <option key={value} value={value}>
              {t(`category.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField label={t("seasonLabel")} value={season} onChange={(event) => setSeason(event.target.value)}>
          {seasons.map((value) => (
            <option key={value} value={value}>
              {seasonName(value)}
            </option>
          ))}
        </SelectField>
      </div>
      <TextArea
        label={t("descriptionLabel")}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={save.isPending} disabled={!title.trim()}>
          {t("save")}
        </Button>
        <Button variant="secondary" onClick={onDone}>
          {t("cancel")}
        </Button>
      </div>
    </form>
  );
}

function Versions({ document }: { document: DocumentDetail }) {
  const t = useTranslations("Documents");
  const [uploading, setUploading] = useState(false);
  return (
    <Card
      flush
      title={t("versionsTitle", { count: document.versions.length, shown: String(document.versions.length) })}
      action={
        document.permissions.edit && !uploading ? (
          <Button variant="secondary" size="sm" onClick={() => setUploading(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newVersion")}
          </Button>
        ) : null
      }
    >
      {uploading ? <NewVersion document={document} onDone={() => setUploading(false)} /> : null}
      <ul className="divide-y divide-line">
        {document.versions.map((version) => (
          <VersionRow key={version.id} document={document} version={version} />
        ))}
      </ul>
    </Card>
  );
}

function NewVersion({ document, onDone }: { document: DocumentDetail; onDone: () => void }) {
  const t = useTranslations("Documents");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const linkHintId = useId();
  const [link, setLink] = useState("");
  const [note, setNote] = useState("");
  const upload = useMutation({
    mutationFn: () => addVersion(document.id, link.trim(), note),
    onSuccess: async () => {
      onDone();
      await refreshDocuments(queryClient);
    },
  });
  return (
    <form
      className="space-y-4 border-b border-line bg-canvas p-4 sm:p-5"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (isWebLink(link)) {
          upload.mutate();
        }
      }}
    >
      {upload.isError ? <Alert tone="error">{errorText(upload.error, tErrors)}</Alert> : null}
      <div className="space-y-1.5">
        <TextField
          label={t("linkLabel")}
          type="url"
          required
          maxLength={500}
          valueDir="ltr"
          placeholder="https://drive.google.com/drive/folders/…"
          aria-describedby={linkHintId}
          value={link}
          onChange={(event) => setLink(event.target.value)}
        />
        <p id={linkHintId} className="text-xs text-muted">
          {t("linkHint")}
        </p>
      </div>
      <TextField label={t("noteLabel")} value={note} onChange={(event) => setNote(event.target.value)} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" loading={upload.isPending} disabled={!isWebLink(link)}>
          {t("sendVersion")}
        </Button>
        <Button variant="ghost" size="sm" onClick={onDone}>
          {t("cancel")}
        </Button>
      </div>
    </form>
  );
}

function VersionRow({ document, version }: { document: DocumentDetail; version: DocumentVersion }) {
  const t = useTranslations("Documents");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const size = useSize();
  const download = useMutation({ mutationFn: () => downloadVersion(document.id, version) });
  const day = (value: string) => format.dateTime(new Date(value), { dateStyle: "medium", numberingSystem: "latn" });

  return (
    <li className="space-y-1.5 px-4 py-3.5 sm:px-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5">
        <span className="font-display text-lg leading-none font-bold text-navy">
          {t("versionNumber", { number: String(version.number) })}
        </span>
        {document.current_version?.id === version.id ? <Badge tone="strong">{t("current")}</Badge> : null}
        {version.link ? (
          <a
            href={safeWebUrl(version.link) ?? undefined}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-w-0 items-center gap-1.5 text-sm font-semibold text-navy underline-offset-2 hover:text-racing hover:underline"
          >
            <ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
            {t("openLink")}
          </a>
        ) : version.has_file ? (
          <>
            <button
              type="button"
              onClick={() => download.mutate()}
              className="min-w-0 text-start text-sm font-semibold break-all text-navy underline-offset-2 hover:text-racing hover:underline"
              aria-label={t("downloadFile", { name: version.file_name })}
            >
              <bdi>{version.file_name}</bdi>
            </button>
            <span className="text-xs text-muted">{size(version.size)}</span>
          </>
        ) : null}
      </div>
      <p className="text-xs text-muted">
        {t("uploadedBy", {
          name: `${version.uploaded_by.first_name} ${version.uploaded_by.last_name}`,
          date: day(version.uploaded_at),
        })}
      </p>
      {version.note ? (
        <p dir="auto" className="text-sm break-words text-ink rtl:text-right">
          {version.note}
        </p>
      ) : null}
      {download.isError ? <Alert tone="error">{errorText(download.error, tErrors)}</Alert> : null}
    </li>
  );
}
