"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Plus, Search, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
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

  return (
    <div className="mx-auto max-w-6xl space-y-6">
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

      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={t("filters.search")}
          type="search"
          icon={<Search />}
          placeholder={t("rateCatalog.searchPlaceholder")}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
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

      {delRate.isError ? <Alert tone="error">{errorText(delRate.error, tErrors)}</Alert> : null}

      {rates.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(rates.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => rates.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !rates.data ? (
        <div className="h-32 animate-pulse rounded-xl border border-line bg-surface" aria-hidden="true" />
      ) : rates.data.length === 0 ? (
        <div className="grid place-items-center gap-2 rounded-xl border border-dashed border-line px-6 py-12 text-center">
          <BookOpen className="size-8 text-muted" aria-hidden="true" />
          <p className="font-medium text-ink">{t("rateCatalog.empty")}</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line bg-surface shadow-card">
          <table className="w-full border-collapse text-start text-sm">
            <thead className="border-b border-line bg-canvas text-xs font-semibold tracking-wider text-muted uppercase">
              <tr>
                <th className="px-4 py-3 text-start">{t("rateCatalog.colType")}</th>
                <th className="px-3 py-3 text-start">{t("rateCatalog.colName")}</th>
                <th className="px-3 py-3 text-start">{t("rateCatalog.colScope")}</th>
                <th className="px-3 py-3 text-end">{t("rateCatalog.colUnitCost")}</th>
                <th className="px-3 py-3 text-end">{t("rateCatalog.colCarbon")}</th>
                {canManageAny ? <th className="px-4 py-3 text-end">{t("rateCatalog.colActions")}</th> : null}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rates.data.map((rate) => (
                <tr key={rate.id} className="hover:bg-canvas/60">
                  <td className="px-4 py-3">
                    <CostTypeBadge type={rate.item_type} />
                  </td>
                  <td className="px-3 py-3">
                    <p className="font-medium text-ink">{rate.name}</p>
                    {rate.default_cost_comment ? (
                      <p className="text-xs text-muted">{rate.default_cost_comment}</p>
                    ) : null}
                  </td>
                  <td className="px-3 py-3">
                    <Badge tone={rate.project ? "info" : "neutral"}>
                      {rate.project ? (projectNames.get(rate.project) ?? `#${rate.project}`) : t("rateCatalog.global")}
                    </Badge>
                  </td>
                  <td className="px-3 py-3 text-end font-semibold text-ink tabular-nums" dir="ltr">
                    {money(rate.default_unit_cost, rate.currency ?? "EUR")} / {rate.default_unit}
                  </td>
                  <td className="px-3 py-3 text-end text-xs text-muted tabular-nums" dir="ltr">
                    {rate.default_unit_carbon_kg
                      ? t("carbonValue", { value: num(rate.default_unit_carbon_kg, 3) })
                      : "—"}
                  </td>
                  {canManageAny ? (
                    <td className="px-4 py-3 text-end">
                      {rate.can_delete ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          aria-label={t("rateCatalog.deleteRate", { name: rate.name })}
                          loading={delRate.isPending && delRate.variables === rate.id}
                          onClick={() => delRate.mutate(rate.id)}
                        >
                          <Trash2 className="size-4" aria-hidden="true" />
                        </Button>
                      ) : null}
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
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
    <section className="space-y-4 rounded-xl border border-navy/30 bg-surface p-5 shadow-card">
      <h2 className="text-base font-semibold text-ink">{t("rateCatalog.newTitle")}</h2>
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
    </section>
  );
}
