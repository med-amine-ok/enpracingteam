"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Layers, Plus, Search } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useDeferredValue, useMemo, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { normalizeText } from "@/features/members/search";
import { useProjects } from "@/features/work/queries";
import { Link, useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { BOM_CURRENCIES, BOM_STATUSES, createBom, type BomCurrency, type BomDocumentList, type BomStatus } from "./api";
import { BomStatusBadge, BomTabs, useBomMoney, useBomNumber } from "./bom-parts";
import { refreshBom, useBomTemplates, useBoms } from "./queries";

export function BomListPage() {
  const t = useTranslations("Bom");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const router = useRouter();

  const me = useMe();
  const projects = useProjects();
  const templates = useBomTemplates();

  const [projectFilter, setProjectFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<BomStatus | "">("");
  const [search, setSearch] = useState("");
  const [creating, setCreating] = useState(false);

  const boms = useBoms({
    ...(projectFilter ? { project: Number(projectFilter) } : {}),
    ...(statusFilter ? { status: statusFilter } : {}),
  });

  const cap = me.data?.capabilities;
  const canCreate = Boolean(
    cap &&
    (cap.is_club_admin ||
      cap.is_system_admin ||
      cap.technical_team_admin_org_ids.length > 0 ||
      cap.managed_project_ids.length > 0),
  );

  const words = normalizeText(useDeferredValue(search)).split(/\s+/).filter(Boolean);
  const shown = useMemo(() => {
    if (!boms.data) {
      return undefined;
    }
    if (words.length === 0) {
      return boms.data;
    }
    return boms.data.filter((doc) => {
      const hay = normalizeText([doc.title, doc.code, doc.project_name, doc.project_code ?? ""].join(" "));
      return words.every((w) => hay.includes(w));
    });
  }, [boms.data, words]);

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.execution")} title={t("title")} description={t("intro")}>
        {canCreate && !creating ? (
          <Button onClick={() => setCreating(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newBom")}
          </Button>
        ) : null}
      </PageHeader>
      <BomTabs current="list" />

      {creating ? (
        <NewBomForm
          existingBoms={boms.data ?? []}
          onCancel={() => setCreating(false)}
          onCreated={(createdId) => {
            setCreating(false);
            router.push(`/bom/${createdId}`);
          }}
        />
      ) : null}

      <FilterBar
        label={t("filters.label")}
        active={[projectFilter, statusFilter].filter(Boolean).length}
        search={
          <TextField
            label={t("filters.search")}
            type="search"
            icon={<Search />}
            placeholder={t("filters.searchPlaceholder")}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        }
      >
        <div className="md:w-56">
          <SelectField
            label={t("filters.project")}
            value={projectFilter}
            onChange={(event) => setProjectFilter(event.target.value)}
          >
            <option value="">{t("filters.allProjects")}</option>
            {(projects.data ?? []).map((proj) => (
              <option key={proj.id} value={proj.id}>
                {proj.name}
              </option>
            ))}
          </SelectField>
        </div>
        <div className="md:w-48">
          <SelectField
            label={t("filters.status")}
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value as BomStatus | "")}
          >
            <option value="">{t("filters.allStatuses")}</option>
            {BOM_STATUSES.map((st) => (
              <option key={st} value={st}>
                {t(`status.${st}`)}
              </option>
            ))}
          </SelectField>
        </div>
      </FilterBar>

      {boms.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(boms.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => boms.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !shown ? (
        <div className="h-64 animate-pulse rounded-lg border border-line bg-surface" aria-hidden="true" />
      ) : shown.length === 0 ? (
        <EmptyState
          icon={<Layers />}
          title={words.length || projectFilter || statusFilter ? t("emptyFiltered") : t("empty")}
        />
      ) : (
        <BomTable rows={shown} />
      )}
      {templates.isError ? <Alert tone="error">{errorText(templates.error, tErrors)}</Alert> : null}
    </PageShell>
  );
}

function BomTable({ rows }: { rows: BomDocumentList[] }) {
  const t = useTranslations("Bom");
  const format = useFormatter();
  const money = useBomMoney();
  const num = useBomNumber();
  const columns: Column<BomDocumentList>[] = [
    {
      key: "document",
      header: t("table.document"),
      cell: (doc) => (
        <div className="flex min-w-0 items-start gap-3">
          <span
            className="slant mt-0.5 grid h-8 w-10 shrink-0 place-items-center bg-info-soft text-navy"
            aria-hidden="true"
          >
            <Layers className="size-4" />
          </span>
          <div className="min-w-0">
            {/* The whole row opens the BOM (the link covers it). */}
            <Link
              href={`/bom/${doc.id}`}
              className="text-sm font-semibold break-words text-navy after:absolute after:inset-0 hover:text-racing"
            >
              <bdi>{doc.title}</bdi>
            </Link>
            <p className="text-xs break-words text-muted">
              <bdi dir="ltr" className="font-mono break-all">
                {doc.code}
              </bdi>
              {" · "}
              <bdi>{doc.template_name}</bdi>
            </p>
          </div>
        </div>
      ),
    },
    { key: "project", header: t("filters.project"), cell: (doc) => <bdi>{doc.project_name}</bdi> },
    {
      key: "revision",
      header: t("table.revision"),
      cell: (doc) => (
        <bdi dir="ltr" className="font-display text-lg leading-none font-bold text-navy italic">
          {doc.revision_label}
        </bdi>
      ),
    },
    { key: "status", header: t("filters.status"), cell: (doc) => <BomStatusBadge status={doc.status} /> },
    {
      key: "carbon",
      header: t("table.carbon"),
      numeric: true,
      className: "whitespace-nowrap",
      cell: (doc) => (
        <span dir="ltr">
          {Number(doc.total_carbon_kg) > 0 ? t("carbonValue", { value: num(doc.total_carbon_kg, 2) }) : "—"}
        </span>
      ),
    },
    {
      key: "cost",
      header: t("table.cost"),
      numeric: true,
      className: "whitespace-nowrap text-navy",
      cell: (doc) => <span dir="ltr">{money(doc.total_cost, doc.currency)}</span>,
    },
    {
      key: "updated",
      header: t("table.updated"),
      className: "whitespace-nowrap text-muted",
      cell: (doc) => format.dateTime(new Date(doc.updated_at), { dateStyle: "medium", numberingSystem: "latn" }),
    },
    {
      key: "open",
      header: t("table.open"),
      hiddenHeader: true,
      className: "@max-3xl:hidden",
      cell: () => <ChevronRight className="size-4 text-subtle rtl:rotate-180" aria-hidden="true" />,
    },
  ];
  return <DataTable label={t("tabs.list")} columns={columns} rows={rows} rowKey={(doc) => doc.id} />;
}

function NewBomForm({
  existingBoms,
  onCancel,
  onCreated,
}: {
  existingBoms: BomDocumentList[];
  onCancel: () => void;
  onCreated: (id: number) => void;
}) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const me = useMe();
  const projects = useProjects();
  const templates = useBomTemplates();
  const cap = me.data?.capabilities;
  const manageableProjects = (projects.data ?? []).filter((proj) => {
    if (cap?.is_club_admin || cap?.is_system_admin) return true;
    return (
      Boolean(cap?.managed_project_ids.includes(proj.id)) ||
      Boolean(cap?.technical_team_admin_org_ids.includes(proj.org_unit.id))
    );
  });

  const [projectId, setProjectId] = useState("");
  const [templateCode, setTemplateCode] = useState("fs_cost_bom_v1");
  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [currency, setCurrency] = useState<BomCurrency>("EUR");
  const [cloneFromId, setCloneFromId] = useState("");
  const [populateSections, setPopulateSections] = useState(true);
  const [validationError, setValidationError] = useState("");

  const create = useMutation({
    mutationFn: () =>
      createBom({
        project_id: Number(projectId),
        template_code: templateCode,
        title: title.trim(),
        ...(code.trim() ? { code: code.trim() } : {}),
        currency,
        clone_from_bom_id: cloneFromId ? Number(cloneFromId) : null,
        populate_default_sections: populateSections,
      }),
    onSuccess: async (created) => {
      await refreshBom(queryClient, created.id);
      onCreated(created.id);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!projectId || !title.trim()) {
      setValidationError(t("form.requiredError"));
      return;
    }
    setValidationError("");
    create.mutate();
  }

  return (
    <Card title={t("form.createTitle")}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("form.project")}
            value={projectId}
            onChange={(event) => setProjectId(event.target.value)}
          >
            <option value="">{t("form.chooseProject")}</option>
            {manageableProjects.map((proj) => (
              <option key={proj.id} value={proj.id}>
                {proj.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("form.template")}
            value={templateCode}
            onChange={(event) => {
              const next = event.target.value;
              setTemplateCode(next);
              const tpl = templates.data?.find((item) => item.code === next);
              if (tpl) {
                setCurrency(tpl.default_currency);
              }
            }}
          >
            {(templates.data ?? []).map((tpl) => (
              <option key={tpl.code} value={tpl.code}>
                {tpl.name}
              </option>
            ))}
          </SelectField>
          <TextField
            label={t("form.title")}
            required
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
          <TextField
            label={t("form.code")}
            valueDir="ltr"
            placeholder={t("form.codePlaceholder")}
            value={code}
            onChange={(event) => setCode(event.target.value)}
          />
          <SelectField
            label={t("form.currency")}
            value={currency}
            onChange={(event) => setCurrency(event.target.value as BomCurrency)}
          >
            {BOM_CURRENCIES.map((cur) => (
              <option key={cur} value={cur}>
                {cur}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("form.cloneFrom")}
            value={cloneFromId}
            onChange={(event) => setCloneFromId(event.target.value)}
          >
            <option value="">{t("form.noClone")}</option>
            {existingBoms.map((doc) => (
              <option key={doc.id} value={doc.id}>
                {doc.title} ({doc.revision_label})
              </option>
            ))}
          </SelectField>
        </div>

        <label className="flex items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            className="size-4 accent-navy"
            checked={populateSections}
            onChange={(event) => setPopulateSections(event.target.checked)}
            disabled={Boolean(cloneFromId)}
          />
          {t("form.populateDefaultSections")}
        </label>

        {validationError || create.isError ? (
          <Alert tone="error">{validationError || errorText(create.error, tErrors)}</Alert>
        ) : null}

        <div className="flex flex-wrap gap-2">
          <Button type="submit" loading={create.isPending}>
            {t("form.create")}
          </Button>
          <Button type="button" variant="secondary" onClick={onCancel}>
            {t("form.cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
