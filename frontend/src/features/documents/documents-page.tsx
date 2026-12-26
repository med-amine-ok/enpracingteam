"use client";

import { FilePlus, FileText, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonClassName } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useOrgUnits } from "@/features/members/use-members";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { CATEGORIES, DOCUMENT_TYPES, type DocumentFilters, type DocumentType, type KnowledgeCategory } from "./api";
import { DocumentList } from "./document-list";
import { KnowledgeTabs, seasonName } from "./document-parts";
import { useDocuments, useFolders } from "./queries";

/** All the team's files the viewer sees: search and filters (category, type, unit, season). */
export function DocumentsPage() {
  const t = useTranslations("Documents");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const units = useOrgUnits();
  const folders = useFolders();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<KnowledgeCategory | "">("");
  const [type, setType] = useState<DocumentType | "">("");
  const [unit, setUnit] = useState("");
  const [season, setSeason] = useState("");
  const words = useDeferredValue(query.trim());
  const filters: DocumentFilters = {
    ...(words ? { q: words } : {}),
    ...(category ? { category } : {}),
    ...(type ? { type } : {}),
    ...(unit ? { org_unit: Number(unit) } : {}),
    ...(season ? { season: Number(season) } : {}),
  };
  const documents = useDocuments(filters);
  // The seasons that have files, newest first: nothing to compute from today's date.
  const seasons = [...new Set((folders.data ?? []).map((folder) => folder.season))].sort((a, b) => b - a);

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.execution")} title={t("title")} description={t("intro")}>
        <Link href="/documents/new" className={buttonClassName()}>
          <FilePlus className="size-4" aria-hidden="true" />
          {t("new")}
        </Link>
      </PageHeader>
      <KnowledgeTabs current="documents" />
      <FilterBar
        label={t("filtersLabel")}
        active={[category, type, unit, season].filter(Boolean).length}
        search={
          <TextField
            label={t("search")}
            type="search"
            icon={<Search />}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        }
      >
        <div className="md:w-52">
          <SelectField
            label={t("categoryLabel")}
            value={category}
            onChange={(event) => setCategory(event.target.value as KnowledgeCategory | "")}
          >
            <option value="">{t("allCategories")}</option>
            {CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {t(`category.${value}`)}
              </option>
            ))}
          </SelectField>
        </div>
        <div className="md:w-40">
          <SelectField
            label={t("typeLabel")}
            value={type}
            onChange={(event) => setType(event.target.value as DocumentType | "")}
          >
            <option value="">{t("allTypes")}</option>
            {DOCUMENT_TYPES.map((value) => (
              <option key={value} value={value}>
                {t(`type.${value}`)}
              </option>
            ))}
          </SelectField>
        </div>
        <div className="md:w-52">
          <SelectField label={t("unitLabel")} value={unit} onChange={(event) => setUnit(event.target.value)}>
            <option value="">{t("allUnits")}</option>
            {(units.data ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </SelectField>
        </div>
        <div className="md:w-40">
          <SelectField label={t("seasonLabel")} value={season} onChange={(event) => setSeason(event.target.value)}>
            <option value="">{t("allSeasons")}</option>
            {seasons.map((value) => (
              <option key={value} value={value}>
                {seasonName(value)}
              </option>
            ))}
          </SelectField>
        </div>
      </FilterBar>
      {documents.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(documents.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => documents.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !documents.data ? (
        <div className="h-64 animate-pulse rounded-lg border border-line bg-surface" aria-hidden="true" />
      ) : documents.data.length === 0 ? (
        <EmptyState icon={<FileText />} title={t("empty")} />
      ) : (
        <DocumentList documents={documents.data} />
      )}
    </PageShell>
  );
}
