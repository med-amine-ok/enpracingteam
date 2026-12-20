"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ShoppingCart, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { generateBomPurchaseRequests, type BomProcurementItem } from "./api";
import { useBomNumber } from "./bom-parts";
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

  return (
    <section
      aria-label={t("procurement.title")}
      className="space-y-4 rounded-xl border border-line bg-surface p-5 shadow-card"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="space-y-0.5">
          <h2 className="text-base font-semibold text-ink">{t("procurement.title")}</h2>
          {preview.data ? (
            <p className="text-xs text-muted">
              {t("procurement.summary", {
                total: String(preview.data.total_purchasable_items),
                shortages: String(preview.data.items_with_shortage),
              })}
            </p>
          ) : null}
        </div>
        <div className="flex items-center gap-2">
          {items.some((i) => i.recommended_order_qty > 0) ? (
            <Button size="sm" variant="secondary" type="button" onClick={selectShortages}>
              {t("procurement.selectShortages")}
            </Button>
          ) : null}
          <Button size="sm" variant="ghost" aria-label={t("close")} onClick={onClose}>
            <X className="size-4" aria-hidden="true" />
          </Button>
        </div>
      </div>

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
          <div className="overflow-x-auto rounded-lg border border-line">
            <table className="w-full border-collapse text-start text-xs">
              <thead className="border-b border-line bg-canvas text-[11px] font-semibold tracking-wider text-muted uppercase">
                <tr>
                  <th className="w-8 px-3 py-2" />
                  <th className="px-3 py-2 text-start">{t("procurement.colItem")}</th>
                  <th className="px-3 py-2 text-end">{t("procurement.colRequired")}</th>
                  <th className="px-3 py-2 text-end">{t("procurement.colStock")}</th>
                  <th className="px-3 py-2 text-end">{t("procurement.colOpenPr")}</th>
                  <th className="px-3 py-2 text-end">{t("procurement.colOrderQty")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {items.map((item) => {
                  const k = itemKey(item);
                  const checked = Boolean(selected[k]);
                  const qtyValue = quantities[k] ?? String(Math.max(1, item.recommended_order_qty));
                  return (
                    <tr key={k} className="hover:bg-canvas/60">
                      <td className="px-3 py-2">
                        <input
                          type="checkbox"
                          aria-label={t("procurement.selectItem", { name: item.name })}
                          checked={checked}
                          onChange={(event) => setSelected((prev) => ({ ...prev, [k]: event.target.checked }))}
                        />
                      </td>
                      <td className="px-3 py-2">
                        <p className="font-medium text-ink">
                          <bdi>{item.name}</bdi>
                        </p>
                        <p className="text-muted">
                          {item.section_code} · {item.assembly_name}
                          {item.parent_part_name ? ` · ${item.parent_part_name}` : ""}
                        </p>
                      </td>
                      <td className="px-3 py-2 text-end tabular-nums" dir="ltr">
                        {num(item.required_qty, 2)} {item.unit}
                      </td>
                      <td className="px-3 py-2 text-end tabular-nums" dir="ltr">
                        {item.stock_available_qty}
                      </td>
                      <td className="px-3 py-2 text-end tabular-nums" dir="ltr">
                        {item.existing_open_pr_qty}
                      </td>
                      <td className="px-3 py-2 text-end">
                        <div className="inline-flex items-center justify-end gap-1.5">
                          {item.recommended_order_qty > 0 ? (
                            <Badge tone="warning">{item.recommended_order_qty}</Badge>
                          ) : (
                            <Badge tone="success">0</Badge>
                          )}
                          {checked ? (
                            <input
                              type="number"
                              min={1}
                              step={1}
                              aria-label={t("procurement.qtyFor", { name: item.name })}
                              value={qtyValue}
                              onChange={(event) => setQuantities((prev) => ({ ...prev, [k]: event.target.value }))}
                              className="w-16 rounded border border-line bg-surface px-2 py-1 text-end text-xs tabular-nums"
                            />
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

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
    </section>
  );
}
