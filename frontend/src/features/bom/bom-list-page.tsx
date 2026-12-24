"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Layers, Plus, Search } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useDeferredValue, useMemo, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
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
  const format = useFormatter();
  const router = useRouter();
  const money = useBomMoney();
  const num = useBomNumber();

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
    <div className="mx-auto max-w-6xl space-y-6">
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

      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label={t("filters.search")}
          type="search"
          icon={<Search />}
          placeholder={t("filters.searchPlaceholder")}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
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

      {boms.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(boms.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => boms.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !shown ? (
        <div className="space-y-3" aria-hidden="true">
          {Array.from({ length: 3 }, (_, idx) => (
            <div key={idx} className="h-24 animate-pulse rounded-xl border border-line bg-surface" />
          ))}
        </div>
      ) : shown.length === 0 ? (
        <div className="grid place-items-center gap-3 rounded-xl border border-dashed border-line px-6 py-14 text-center">
          <Layers className="size-8 text-muted" aria-hidden="true" />
          <p className="font-medium text-ink">
            {words.length || projectFilter || statusFilter ? t("emptyFiltered") : t("empty")}
          </p>
        </div>
      ) : (
        <ul className="space-y-3">
          {shown.map((doc) => (
            <li
              key={doc.id}
              className="relative flex flex-wrap items-center justify-between gap-4 rounded-xl border border-line bg-surface p-5 shadow-card transition-colors hover:bg-canvas"
            >
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    href={`/bom/${doc.id}`}
                    className="text-base font-semibold text-ink after:absolute after:inset-0 hover:underline focus-visible:underline"
                  >
                    <bdi>{doc.title}</bdi>
                  </Link>
                  <Badge tone="neutral">
                    <bdi dir="ltr">{doc.revision_label}</bdi>
                  </Badge>
                  <BomStatusBadge status={doc.status} />
                </div>
                <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                  <span className="font-medium text-ink">{doc.project_name}</span>
                  <span>{doc.template_name}</span>
                  <span dir="ltr">{doc.code}</span>
                  <span>
                    {format.dateTime(new Date(doc.updated_at), {
                      dateStyle: "medium",
                      numberingSystem: "latn",
                    })}
                  </span>
                </p>
              </div>
              <div className="text-end">
                <p className="text-lg font-semibold text-ink tabular-nums" dir="ltr">
                  {money(doc.total_cost, doc.currency)}
                </p>
                {Number(doc.total_carbon_kg) > 0 ? (
                  <p className="text-xs text-muted tabular-nums" dir="ltr">
                    {t("carbonValue", { value: num(doc.total_carbon_kg, 2) })}
                  </p>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
      {templates.isError ? <Alert tone="error">{errorText(templates.error, tErrors)}</Alert> : null}
    </div>
  );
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
    <section className="space-y-4 rounded-xl border border-navy/30 bg-surface p-5 shadow-card sm:p-6">
      <h2 className="text-base font-semibold text-ink">{t("form.createTitle")}</h2>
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
    </section>
  );
}
