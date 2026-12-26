"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ShoppingCart } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable, type Column } from "@/components/ui/data-table";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { generateBomPurchaseRequests, type BomProcurementItem } from "./api";
import { BomPanel, useBomNumber } from "./bom-parts";
import { refreshBom, useBomProcurementPreview } from "./queries";

function itemKey(item: BomProcurementItem) {
  return `${item.source_type}:${item.source_id}`;
}

export function BomProcurementPanel({ bomId, onClose }: { bomId: number; onClose: () => void }) {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const num = useBomNumber();
  const queryClient = useQueryClient();
  const preview = useBomProcurementPreview(bomId, true);

  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const [priority, setPriority] = useState<"high" | "medium" | "low" | "">("medium");
  const [notes, setNotes] = useState("");
  const [createdCount, setCreatedCount] = useState<number | null>(null);

  const items = preview.data?.items ?? [];

  const generate = useMutation({
    mutationFn: () => {
      const selections = items
        .filter((item) => selected[itemKey(item)])
        .map((item) => {
          const k = itemKey(item);
          const customQty = quantities[k] !== undefined ? Number(quantities[k]) : item.recommended_order_qty;
          return {
            source_type: item.source_type,
            source_id: item.source_id,
            quantity: customQty > 0 ? Math.floor(customQty) : 1,
          };
        });
      return generateBomPurchaseRequests(bomId, {
        selections,
        priority: priority || null,
        notes: notes.trim(),
      });
    },
    onSuccess: async (res) => {
      setCreatedCount(res.created.length);
      setSelected({});
      await refreshBom(queryClient, bomId);
    },
  });

  const selectedCount = Object.values(selected).filter(Boolean).length;

  function selectShortages() {
    const next: Record<string, boolean> = {};
    for (const item of items) {
      if (item.recommended_order_qty > 0) {
        next[itemKey(item)] = true;
      }
    }
    setSelected(next);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (selectedCount > 0) {
      generate.mutate();
    }
  }

  const columns: Column<BomProcurementItem>[] = [
    {
      key: "item",
      header: t("procurement.colItem"),
      cell: (item) => {
        const k = itemKey(item);
        return (
          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              className="mt-0.5 size-4 shrink-0 accent-navy"
              aria-label={t("procurement.selectItem", { name: item.name })}
              checked={Boolean(selected[k])}
              onChange={(event) => setSelected((prev) => ({ ...prev, [k]: event.target.checked }))}
            />
            <span className="min-w-0">
              <span className="block font-semibold break-words text-navy">
                <bdi>{item.name}</bdi>
              </span>
              <span className="block text-xs break-words text-muted">
                <bdi>{item.section_code}</bdi> · <bdi>{item.assembly_name}</bdi>
                {item.parent_part_name ? (
                  <>
                    {" · "}
                    <bdi>{item.parent_part_name}</bdi>
                  </>
                ) : null}
              </span>
            </span>
          </label>
        );
      },
    },
    {
      key: "required",
      header: t("procurement.colRequired"),
      numeric: true,
      className: "whitespace-nowrap",
      cell: (item) => (
        <span dir="ltr">
          {num(item.required_qty, 2)} {item.unit}
        </span>
      ),
    },
    {
      key: "stock",
      header: t("procurement.colStock"),
      numeric: true,
      cell: (item) => String(item.stock_available_qty),
    },
    {
      key: "open",
      header: t("procurement.colOpenPr"),
      numeric: true,
      cell: (item) => String(item.existing_open_pr_qty),
    },
    {
      key: "order",
      header: t("procurement.colOrderQty"),
      className: "@3xl:text-end",
      cell: (item) => {
        const k = itemKey(item);
        return (
          <span className="inline-flex items-center justify-end gap-2">
            <Badge tone={item.recommended_order_qty > 0 ? "warning" : "success"}>{item.recommended_order_qty}</Badge>
            {selected[k] ? (
              <input
                type="number"
                min={1}
                step={1}
                aria-label={t("procurement.qtyFor", { name: item.name })}
                value={quantities[k] ?? String(Math.max(1, item.recommended_order_qty))}
                onChange={(event) => setQuantities((prev) => ({ ...prev, [k]: event.target.value }))}
                className="h-9 w-20 rounded-md border border-line bg-surface px-2 text-end text-sm tabular-nums shadow-xs focus:border-navy focus:ring-3 focus:ring-navy/10 focus:outline-none"
              />
            ) : null}
          </span>
        );
      },
    },
  ];

  return (
    <BomPanel
      title={t("procurement.title")}
      description={
        preview.data
          ? t("procurement.summary", {
              total: String(preview.data.total_purchasable_items),
              shortages: String(preview.data.items_with_shortage),
            })
          : undefined
      }
      onClose={onClose}
      action={
        items.some((i) => i.recommended_order_qty > 0) ? (
          <Button size="sm" variant="secondary" type="button" onClick={selectShortages}>
            {t("procurement.selectShortages")}
          </Button>
        ) : null
      }
    >
      {createdCount !== null ? (
        <Alert tone="success">
          {t("procurement.createdSuccess", { count: String(createdCount) })}{" "}
          <Link href="/purchasing" className="font-semibold underline">
            {t("procurement.openPurchasing")}
          </Link>
        </Alert>
      ) : null}

      {preview.isError ? (
        <Alert tone="error">{errorText(preview.error, tErrors)}</Alert>
      ) : !preview.data ? (
        <div className="h-28 animate-pulse rounded-lg bg-canvas" aria-hidden="true" />
      ) : items.length === 0 ? (
        <p className="text-sm text-muted">{t("procurement.empty")}</p>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <DataTable
            label={t("procurement.title")}
            columns={columns}
            rows={items}
            rowKey={itemKey}
            className="shadow-none"
          />

          <div className="grid gap-3 sm:grid-cols-3">
            <SelectField
              label={t("procurement.priority")}
              value={priority}
              onChange={(event) => setPriority(event.target.value as "high" | "medium" | "low" | "")}
            >
              <option value="high">{t("procurement.priorityHigh")}</option>
              <option value="medium">{t("procurement.priorityMedium")}</option>
              <option value="low">{t("procurement.priorityLow")}</option>
            </SelectField>
            <div className="sm:col-span-2">
              <TextField
                label={t("procurement.notes")}
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
              />
            </div>
          </div>

          {generate.isError ? <Alert tone="error">{errorText(generate.error, tErrors)}</Alert> : null}

          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={selectedCount === 0} loading={generate.isPending}>
              <ShoppingCart className="size-4" aria-hidden="true" />
              {t("procurement.generateButton", { count: String(selectedCount) })}
            </Button>
          </div>
        </form>
      )}
    </BomPanel>
  );
}
