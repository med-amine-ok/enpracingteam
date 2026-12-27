"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { errorText } from "@/lib/error-text";
import {
  BOM_UNITS,
  COST_ITEM_TYPES,
  MAKE_OR_BUY_OPTIONS,
  createBomAssembly,
  createBomCostItem,
  createBomLine,
  createBomSection,
  type BomRateCatalogItem,
  type BomUnit,
  type CostItemType,
  type MakeOrBuy,
} from "./api";
import { refreshBom } from "./queries";

export function AddSectionForm({ bomId, onClose }: { bomId: number; onClose: () => void }) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [colorHex, setColorHex] = useState("#7FA6D6");

  const save = useMutation({
    mutationFn: () =>
      createBomSection(bomId, { code: code.trim().toUpperCase(), name: name.trim(), color_hex: colorHex }),
    onSuccess: async () => {
      await refreshBom(queryClient, bomId);
      onClose();
    },
  });

  return (
    <form
      className="space-y-3 border-b border-line bg-canvas px-4 py-4 sm:px-5"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (code.trim() && name.trim()) {
          save.mutate();
        }
      }}
    >
      <h3 className="text-sm font-semibold text-navy">{t("tree.newSectionTitle")}</h3>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label={t("tree.sectionCode")}
          required
          valueDir="ltr"
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
        <TextField label={t("tree.sectionName")} required value={name} onChange={(e) => setName(e.target.value)} />
        <TextField
          label={t("tree.colorHex")}
          valueDir="ltr"
          value={colorHex}
          onChange={(e) => setColorHex(e.target.value)}
        />
      </div>
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <div className="flex gap-2">
        <Button type="submit" size="sm" loading={save.isPending} disabled={!code.trim() || !name.trim()}>
          {t("form.create")}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onClose}>
          {t("form.cancel")}
        </Button>
      </div>
    </form>
  );
}

export function AddAssemblyForm({
  bomId,
  sectionId,
  onClose,
}: {
  bomId: number;
  sectionId: number;
  onClose: () => void;
}) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");

  const save = useMutation({
    mutationFn: () =>
      createBomAssembly(sectionId, {
        ...(code.trim() ? { code: code.trim() } : {}),
        name: name.trim(),
      }),
    onSuccess: async () => {
      await refreshBom(queryClient, bomId);
      onClose();
    },
  });

  return (
    <form
      className="space-y-3 rounded-md border border-line bg-surface p-3 sm:p-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (name.trim()) {
          save.mutate();
        }
      }}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label={t("tree.assemblyName")} required value={name} onChange={(e) => setName(e.target.value)} />
        <TextField
          label={t("tree.assemblyCode")}
          valueDir="ltr"
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
      </div>
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <div className="flex gap-2">
        <Button type="submit" size="sm" loading={save.isPending} disabled={!name.trim()}>
          {t("form.create")}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onClose}>
          {t("form.cancel")}
        </Button>
      </div>
    </form>
  );
}

export function AddLineForm({
  bomId,
  assemblyId,
  onClose,
}: {
  bomId: number;
  assemblyId: number;
  onClose: () => void;
}) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [makeOrBuy, setMakeOrBuy] = useState<MakeOrBuy>("b");
  const [quantity, setQuantity] = useState("1");
  const [unit, setUnit] = useState<BomUnit>("pcs");
  const [unitCost, setUnitCost] = useState("");

  const save = useMutation({
    mutationFn: () =>
      createBomLine(assemblyId, {
        name: name.trim(),
        make_or_buy: makeOrBuy,
        quantity,
        unit,
        ...(makeOrBuy === "b" && unitCost.trim() ? { unit_cost: unitCost.trim() } : {}),
      }),
    onSuccess: async () => {
      await refreshBom(queryClient, bomId);
      onClose();
    },
  });

  return (
    <form
      className="space-y-3 rounded-md border border-line bg-surface p-3 sm:p-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (name.trim()) {
          save.mutate();
        }
      }}
    >
      <div className="grid gap-3 sm:grid-cols-5">
        <div className="sm:col-span-2">
          <TextField label={t("tree.lineName")} required value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <SelectField
          label={t("tree.makeOrBuyLabel")}
          value={makeOrBuy}
          onChange={(e) => setMakeOrBuy(e.target.value as MakeOrBuy)}
        >
          {MAKE_OR_BUY_OPTIONS.map((v) => (
            <option key={v} value={v}>
              {t(`makeOrBuy.${v}`)}
            </option>
          ))}
        </SelectField>
        <TextField
          label={t("tree.quantity")}
          type="number"
          min={0.0001}
          step="any"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
        />
        <SelectField label={t("tree.unit")} value={unit} onChange={(e) => setUnit(e.target.value as BomUnit)}>
          {BOM_UNITS.map((u) => (
            <option key={u} value={u}>
              {u}
            </option>
          ))}
        </SelectField>
      </div>
      {makeOrBuy === "b" ? (
        <div className="max-w-xs">
          <TextField
            label={t("tree.unitCost")}
            type="number"
            min={0}
            step="any"
            value={unitCost}
            onChange={(e) => setUnitCost(e.target.value)}
          />
        </div>
      ) : null}
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <div className="flex gap-2">
        <Button type="submit" size="sm" loading={save.isPending} disabled={!name.trim()}>
          {t("form.create")}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onClose}>
          {t("form.cancel")}
        </Button>
      </div>
    </form>
  );
}

export function AddCostItemForm({
  bomId,
  lineId,
  rateCatalog,
  onClose,
}: {
  bomId: number;
  lineId: number;
  rateCatalog: BomRateCatalogItem[];
  onClose: () => void;
}) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [rateId, setRateId] = useState("");
  const [itemType, setItemType] = useState<CostItemType>("M");
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [unit, setUnit] = useState<BomUnit>("pcs");
  const [unitCost, setUnitCost] = useState("");

  const save = useMutation({
    mutationFn: () =>
      createBomCostItem(lineId, {
        item_type: itemType,
        name: name.trim(),
        comments: "",
        quantity,
        unit,
        ...(unitCost.trim() ? { unit_cost: unitCost.trim() } : {}),
        ...(rateId ? { rate_catalog_item_id: Number(rateId) } : {}),
      }),
    onSuccess: async () => {
      await refreshBom(queryClient, bomId);
      onClose();
    },
  });

  function applyRate(selectedId: string) {
    setRateId(selectedId);
    const rate = rateCatalog.find((r) => String(r.id) === selectedId);
    if (rate) {
      setItemType(rate.item_type);
      setName(rate.name);
      setUnit(rate.default_unit ?? "pcs");
      if (rate.default_unit_cost) {
        setUnitCost(rate.default_unit_cost);
      }
    }
  }

  return (
    <form
      className="space-y-3 rounded-md border border-line bg-surface p-3 sm:p-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (name.trim()) {
          save.mutate();
        }
      }}
    >
      {rateCatalog.length > 0 ? (
        <SelectField label={t("tree.ratePreset")} value={rateId} onChange={(e) => applyRate(e.target.value)}>
          <option value="">{t("tree.chooseRatePreset")}</option>
          {rateCatalog.map((r) => (
            <option key={r.id} value={r.id}>
              [{r.item_type}] {r.name} ({r.default_unit_cost ?? "—"} {r.currency}/{r.default_unit})
            </option>
          ))}
        </SelectField>
      ) : null}
      <div className="grid gap-3 sm:grid-cols-5">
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
        <div className="sm:col-span-2">
          <TextField label={t("tree.costItemName")} required value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <TextField
          label={t("tree.quantity")}
          type="number"
          min={0.0001}
          step="any"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
        />
        <TextField
          label={t("tree.unitCost")}
          type="number"
          min={0}
          step="any"
          value={unitCost}
          onChange={(e) => setUnitCost(e.target.value)}
        />
      </div>
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <div className="flex gap-2">
        <Button type="submit" size="sm" loading={save.isPending} disabled={!name.trim()}>
          {t("form.create")}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onClose}>
          {t("form.cancel")}
        </Button>
      </div>
    </form>
  );
}
