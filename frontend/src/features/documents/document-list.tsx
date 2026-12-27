"use client";

import {
  Box,
  ChevronRight,
  ClipboardList,
  DraftingCompass,
  File,
  FileText,
  Film,
  FolderClosed,
  GraduationCap,
  HelpCircle,
  ListChecks,
  type LucideIcon,
} from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { UnitMark } from "@/components/ui/unit-mark";
import { useUnitLivery } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import type { DocumentItem, DocumentType } from "./api";
import { seasonName, useSize } from "./document-parts";

const TYPE_ICONS: Record<DocumentType, LucideIcon> = {
  technical_doc: FileText,
  report: ClipboardList,
  procedure: ListChecks,
  tutorial: GraduationCap,
  cad: Box,
  drawing: DraftingCompass,
  admin: FolderClosed,
  faq: HelpCircle,
  media: Film,
  other: File,
};

/** The columns of the list, from the place of a large screen. */
const COLUMNS =
  "@4xl:grid @4xl:grid-cols-[minmax(0,1.6fr)_9.5rem_minmax(0,1.1fr)_11rem_8.5rem_1rem] @4xl:items-center @4xl:gap-x-4";

/** Documents one under the other: type, unit, version and season lined up on a large screen. */
export function DocumentList({ documents }: { documents: DocumentItem[] }) {
  const t = useTranslations("Documents");
  return (
    <div className="@container overflow-hidden rounded-lg border border-line bg-surface shadow-card">
      <div
        aria-hidden="true"
        className={cn("hidden border-b border-line bg-canvas px-5 py-3 text-xs font-semibold text-muted", COLUMNS)}
      >
        <span>{t("columns.document")}</span>
        <span>{t("typeLabel")}</span>
        <span>{t("unitLabel")}</span>
        <span>{t("columns.version")}</span>
        <span>{t("seasonLabel")}</span>
      </div>
      <ul className="divide-y divide-line">
        {documents.map((document) => (
          <DocumentRow key={document.id} document={document} />
        ))}
      </ul>
    </div>
  );
}

function DocumentRow({ document }: { document: DocumentItem }) {
  const t = useTranslations("Documents");
  const format = useFormatter();
  const size = useSize();
  const liveryOf = useUnitLivery();
  const current = document.current_version;
  const unit = document.org_unit;
  const under = [document.project?.name, document.subsystem?.name].filter(Boolean).join(" · ");
  const Icon = TYPE_ICONS[document.type];
  const locale = useLocale();
  // Isolated in an Arabic sentence, or the two years change places.
  const years = locale === "ar" ? `\u2066${seasonName(document.season)}\u2069` : seasonName(document.season);
  return (
    <li>
      <Link
        href={`/documents/${document.id}`}
        className={cn(
          "group block space-y-2 px-4 py-3.5 text-sm transition-colors hover:bg-canvas focus-visible:-outline-offset-2 sm:px-5 @4xl:min-h-16 @4xl:space-y-0 @4xl:py-2.5",
          COLUMNS,
        )}
      >
        <span className="flex min-w-0 items-start gap-3">
          <span className="slant grid h-9 w-11 shrink-0 place-items-center bg-info-soft text-navy" aria-hidden="true">
            <Icon className="size-4.5" />
          </span>
          <span className="min-w-0 self-center">
            <span
              dir="auto"
              className="block font-semibold break-words text-navy group-hover:text-racing rtl:text-right"
            >
              {document.title}
            </span>
            {document.category ? (
              <span className="block text-xs text-muted">{t(`category.${document.category}`)}</span>
            ) : null}
          </span>
        </span>
        <span className="flex flex-wrap items-center gap-x-4 gap-y-1.5 ps-14 @4xl:contents">
          <span>
            <Badge tone="neutral">{t(`type.${document.type}`)}</Badge>
          </span>
          <span className="min-w-0 space-y-0.5">
            {unit ? (
              <UnitMark color={liveryOf(unit.code, unit.type).color}>{unit.name}</UnitMark>
            ) : (
              <span className="text-muted">{t("wholeTeam")}</span>
            )}
            {under ? <bdi className="block text-xs break-words text-muted">{under}</bdi> : null}
          </span>
          <span className="text-muted">
            {current
              ? t(current.has_file ? "currentVersionFile" : "currentVersion", {
                  number: String(current.number),
                  date: format.dateTime(new Date(current.uploaded_at), {
                    dateStyle: "medium",
                    numberingSystem: "latn",
                  }),
                  size: size(current.size),
                })
              : null}
          </span>
          <span className="whitespace-nowrap text-muted">{t("season", { season: years })}</span>
        </span>
        <ChevronRight className="hidden size-4 text-subtle @4xl:block rtl:rotate-180" aria-hidden="true" />
      </Link>
    </li>
  );
}
