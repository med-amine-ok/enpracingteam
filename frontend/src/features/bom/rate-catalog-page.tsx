"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Plus, Search, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useState, type FormEvent } from "react";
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
import { useProjects } from "@/features/work/queries";
import { errorText } from "@/lib/error-text";
import {
  BOM_CURRENCIES,
  BOM_UNITS,
  COST_ITEM_TYPES,
  createRateCatalogItem,
  deleteRateCatalogItem,
  type BomCurrency,
  type BomRateCatalogItem,
  type BomUnit,
  type CostItemType,
} from "./api";
import { BomTabs, CostTypeBadge, useBomMoney, useBomNumber } from "./bom-parts";
import { refreshBom, useRateCatalog } from "./queries";

export function RateCatalogPage() {
  const t = useTranslations("Bom");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const money = useBomMoney();
  const num = useBomNumber();

  const me = useMe();
  const projects = useProjects();
  const [typeFilter, setTypeFilter] = useState<CostItemType | "">("");
  const [search, setSearch] = useState("");
  const [adding, setAdding] = useState(false);

  const deferredSearch = useDeferredValue(search).trim();
  const rates = useRateCatalog({
    ...(typeFilter ? { item_type: typeFilter } : {}),
    ...(deferredSearch ? { search: deferredSearch } : {}),
  });

  const cap = me.data?.capabilities;
  // SEC-M06: Global rate catalog items (project=null) are strictly Club System Admin only.
  const canManageGlobal = Boolean(cap && (cap.is_club_admin || cap.is_system_admin));
  const canManageAny =
    canManageGlobal ||
    Boolean(cap && (cap.technical_team_admin_org_ids.length > 0 || cap.managed_project_ids.length > 0));

  const delRate = useMutation({
    mutationFn: (id: number) => deleteRateCatalogItem(id),
    onSuccess: () => refreshBom(queryClient),
  });

  const projectNames = new Map((projects.data ?? []).map((p) => [p.id, p.name]));

  const columns: Column<BomRateCatalogItem>[] = [
    {
      key: "name",
      header: t("rateCatalog.colName"),
      cell: (rate) => (
        <div className="min-w-0">
          <p dir="auto" className="font-semibold break-words text-navy rtl:text-right">
            {rate.name}
          </p>
          {rate.default_cost_comment ? (
            <p dir="auto" className="text-xs text-muted rtl:text-right">
              {rate.default_cost_comment}
            </p>
          ) : null}
        </div>
      ),
    },
    { key: "type", header: t("rateCatalog.colType"), cell: (rate) => <CostTypeBadge type={rate.item_type} /> },
    {
      key: "scope",
      header: t("rateCatalog.colScope"),
      cell: (rate) =>
        rate.project ? (
          <bdi>{projectNames.get(rate.project) ?? `#${rate.project}`}</bdi>
        ) : (
          <span className="text-muted">{t("rateCatalog.global")}</span>
        ),
    },
    {
      key: "cost",
      header: t("rateCatalog.colUnitCost"),
      numeric: true,
      className: "whitespace-nowrap text-navy",
      cell: (rate) => (
        <span dir="ltr">
          {money(rate.default_unit_cost, rate.currency ?? "EUR")}
          <span className="font-sans text-xs font-normal text-muted"> / {rate.default_unit}</span>
        </span>
      ),
    },
    {
      key: "carbon",
      header: t("rateCatalog.colCarbon"),
      numeric: true,
      className: "whitespace-nowrap",
      cell: (rate) => (
        <span dir="ltr">
          {rate.default_unit_carbon_kg ? t("carbonValue", { value: num(rate.default_unit_carbon_kg, 3) }) : "—"}
        </span>
      ),
    },
    ...(canManageAny
      ? [
          {
            key: "actions",
            header: t("rateCatalog.colActions"),
            hiddenHeader: true,
            className: "@max-3xl:justify-end @3xl:text-end",
            cell: (rate: BomRateCatalogItem) =>
              rate.can_delete ? (
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label={t("rateCatalog.deleteRate", { name: rate.name })}
                  loading={delRate.isPending && delRate.variables === rate.id}
                  onClick={() => delRate.mutate(rate.id)}
                >
                  <Trash2 className="size-4" aria-hidden="true" />
                </Button>
              ) : null,
          },
        ]
      : []),
  ];

  return (
    <PageShell>
      <PageHeader
        eyebrow={tShell("groups.execution")}
        title={t("rateCatalog.title")}
        description={t("rateCatalog.intro")}
      >
        {canManageAny && !adding ? (
          <Button onClick={() => setAdding(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("rateCatalog.addRate")}
          </Button>
        ) : null}
      </PageHeader>
      <BomTabs current="rateCatalog" />

      {adding ? <NewRateForm canManageGlobal={canManageGlobal} onClose={() => setAdding(false)} /> : null}

      <FilterBar
        label={t("filters.label")}
        active={typeFilter ? 1 : 0}
        search={
          <TextField
            label={t("filters.search")}
            type="search"
            icon={<Search />}
            placeholder={t("rateCatalog.searchPlaceholder")}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        }
      >
        <div className="md:w-56">
          <SelectField
            label={t("tree.costTypeLabel")}
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value as CostItemType | "")}
          >
            <option value="">{t("rateCatalog.allTypes")}</option>
            {COST_ITEM_TYPES.map((ct) => (
              <option key={ct} value={ct}>
                {ct} — {t(`costType.${ct}`)}
              </option>
            ))}
          </SelectField>
        </div>
      </FilterBar>

      {delRate.isError ? <Alert tone="error">{errorText(delRate.error, tErrors)}</Alert> : null}

      {rates.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(rates.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => rates.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !rates.data ? (
        <div className="h-64 animate-pulse rounded-lg border border-line bg-surface" aria-hidden="true" />
      ) : rates.data.length === 0 ? (
        <EmptyState icon={<BookOpen />} title={t("rateCatalog.empty")} />
      ) : (
        <DataTable label={t("rateCatalog.title")} columns={columns} rows={rates.data} rowKey={(rate) => rate.id} />
      )}
    </PageShell>
  );
}

function NewRateForm({ canManageGlobal, onClose }: { canManageGlobal: boolean; onClose: () => void }) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const me = useMe();
  const projects = useProjects();
  const cap = me.data?.capabilities;
  const selectableProjects = (projects.data ?? []).filter((p) => {
    if (canManageGlobal) return true;
    return (
      Boolean(cap?.managed_project_ids.includes(p.id)) ||
      Boolean(cap?.technical_team_admin_org_ids.includes(p.org_unit.id))
    );
  });

  const [itemType, setItemType] = useState<CostItemType>("M");
  const [name, setName] = useState("");
  const [projectId, setProjectId] = useState(
    !canManageGlobal && selectableProjects.length > 0 ? String(selectableProjects[0].id) : "",
  );
  const [unit, setUnit] = useState<BomUnit>("kg");
  const [currency, setCurrency] = useState<BomCurrency>("EUR");
  const [unitCost, setUnitCost] = useState("");
  const [unitCarbon, setUnitCarbon] = useState("");

  const save = useMutation({
    mutationFn: () =>
      createRateCatalogItem({
        item_type: itemType,
        name: name.trim(),
        project: projectId ? Number(projectId) : null,
        default_unit: unit,
        currency,
        default_unit_cost: unitCost.trim() || null,
        default_unit_carbon_kg: unitCarbon.trim() || null,
      }),
    onSuccess: async () => {
      await refreshBom(queryClient);
      onClose();
    },
  });

  return (
    <Card title={t("rateCatalog.newTitle")}>
      <form
        className="space-y-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (name.trim()) {
            save.mutate();
          }
        }}
      >
        <div className="grid gap-4 sm:grid-cols-3">
          <SelectField
            label={t("tree.costTypeLabel")}
            value={itemType}
            onChange={(e) => setItemType(e.target.value as CostItemType)}
          >
            {COST_ITEM_TYPES.map((ct) => (
              <option key={ct} value={ct}>
                {ct} — {t(`costType.${ct}`)}
              </option>
            ))}
          </SelectField>
          <TextField label={t("rateCatalog.colName")} required value={name} onChange={(e) => setName(e.target.value)} />
          <SelectField
            label={t("rateCatalog.colScope")}
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
          >
            {canManageGlobal ? <option value="">{t("rateCatalog.global")}</option> : null}
            {selectableProjects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </SelectField>
          <SelectField label={t("tree.unit")} value={unit} onChange={(e) => setUnit(e.target.value as BomUnit)}>
            {BOM_UNITS.map((u) => (
              <option key={u} value={u}>
                {u}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("form.currency")}
            value={currency}
            onChange={(e) => setCurrency(e.target.value as BomCurrency)}
          >
            {BOM_CURRENCIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </SelectField>
          <TextField
            label={t("tree.unitCost")}
            type="number"
            min={0}
            step="any"
            value={unitCost}
            onChange={(e) => setUnitCost(e.target.value)}
          />
          <TextField
            label={t("rateCatalog.colCarbon")}
            type="number"
            min={0}
            step="any"
            value={unitCarbon}
            onChange={(e) => setUnitCarbon(e.target.value)}
          />
        </div>
        {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
        <div className="flex gap-2">
          <Button type="submit" loading={save.isPending} disabled={!name.trim()}>
            {t("form.create")}
          </Button>
          <Button type="button" variant="secondary" onClick={onClose}>
            {t("form.cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
