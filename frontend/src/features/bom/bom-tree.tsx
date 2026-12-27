"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ChevronDown, ChevronRight, Layers, Plus, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  deleteBomAssembly,
  deleteBomCostItem,
  deleteBomLine,
  deleteBomSection,
  type BomAssembly,
  type BomCostItem,
  type BomCurrency,
  type BomDocumentDetail,
  type BomLine,
  type BomRateCatalogItem,
  type BomSection,
} from "./api";
import { AddAssemblyForm, AddCostItemForm, AddLineForm, AddSectionForm } from "./bom-forms";
import { CostTypeBadge, MakeBuyBadge, useBomMoney, useBomNumber } from "./bom-parts";
import { refreshBom } from "./queries";

/** The columns, from the place of a large screen: the four levels share them, so that the costs line up. */
const COLUMNS =
  "@5xl:grid @5xl:grid-cols-[minmax(0,1fr)_7rem_7.5rem_8.5rem] @5xl:items-center @5xl:gap-x-4 @5xl:group-data-editable/tree:grid-cols-[minmax(0,1fr)_7rem_7.5rem_8.5rem_14.5rem]";

/** How far each level stands under the one above it. */
const INDENT = { 1: "", 2: "ps-3 @5xl:ps-7", 3: "ps-6 @5xl:ps-14", 4: "ps-9 @5xl:ps-24" };

/**
 * The four levels of a BOM (section, assembly, part, P/M/F/T item) in one table: the deeper, the further in. Its
 * header stays under the top bar while one goes down the list, with the total cost.
 */
export function BomTree({ bom, rateCatalog }: { bom: BomDocumentDetail; rateCatalog: BomRateCatalogItem[] }) {
  const t = useTranslations("Bom");
  const money = useBomMoney();
  const [addingSection, setAddingSection] = useState(false);
  const isDraft = bom.status === "draft";

  return (
    // No hidden overflow here: the header would no longer stay in view.
    <section
      data-editable={isEditable(bom) || undefined}
      className="group/tree @container rounded-lg border border-line bg-surface shadow-card"
    >
      <div className="sticky top-15 z-20 rounded-t-lg border-b border-line bg-surface">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-2.5 sm:px-5">
          <h2 className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
            <span className="heading-mark" aria-hidden="true" />
            {t("workspace.structureTitle", { count: String(bom.sections.length) })}
          </h2>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <p className="flex items-baseline gap-2">
              <bdi dir="ltr" className="font-display text-base font-bold text-muted italic">
                {bom.revision_label}
              </bdi>
              <span className="font-display text-xl leading-none font-bold text-navy tabular-nums" dir="ltr">
                {money(bom.total_cost, bom.currency)}
              </span>
            </p>
            {isDraft && bom.permissions.can_manage && !addingSection ? (
              <Button size="sm" variant="secondary" onClick={() => setAddingSection(true)}>
                <Plus className="size-4" aria-hidden="true" />
                {t("tree.addSection")}
              </Button>
            ) : null}
          </div>
        </div>
        {bom.sections.length > 0 ? (
          <div
            aria-hidden="true"
            className={cn("hidden border-t border-line bg-canvas px-5 py-2 text-xs font-semibold text-muted", COLUMNS)}
          >
            <span>{t("tree.colItem")}</span>
            <span className="text-end">{t("tree.quantity")}</span>
            <span className="text-end">{t("tree.unitCost")}</span>
            <span className="text-end">{t("table.cost")}</span>
          </div>
        ) : null}
      </div>

      {addingSection ? <AddSectionForm bomId={bom.id} onClose={() => setAddingSection(false)} /> : null}

      {bom.sections.length === 0 ? (
        <div className="grid place-items-center gap-3 px-6 py-12 text-center">
          <Layers className="size-8 text-subtle" aria-hidden="true" />
          <p className="font-medium text-ink">{t("tree.noSections")}</p>
        </div>
      ) : (
        <ul>
          {bom.sections.map((section) => (
            <SectionRow key={section.id} bom={bom} section={section} rateCatalog={rateCatalog} />
          ))}
        </ul>
      )}
    </section>
  );
}

/** Somebody who can change something in the tree has a column of buttons at the end of the rows. */
function isEditable(bom: BomDocumentDetail) {
  const { can_manage, can_edit_dept } = bom.permissions;
  return (
    bom.status === "draft" &&
    (can_manage ||
      can_edit_dept ||
      bom.sections.some((section) => section.assemblies.some((item) => item.can_edit || item.can_add_line)))
  );
}

/** One row of the tree, whatever its level. In a narrow place, the figures go under the name. */
function Row({
  level,
  name,
  quantity,
  unitCost,
  total,
  actions,
  className,
}: {
  level: 1 | 2 | 3 | 4;
  name: ReactNode;
  quantity?: string;
  unitCost?: string;
  total: string;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center gap-x-3 gap-y-1.5 px-4 py-2 text-sm @5xl:min-h-12 @5xl:px-5",
        COLUMNS,
        className,
      )}
    >
      <div className={cn("min-w-0 @max-5xl:basis-full", INDENT[level])}>{name}</div>
      <div
        className={cn(
          "flex flex-auto items-baseline justify-between gap-3 @5xl:contents",
          level > 1 && "@max-5xl:ms-3",
          level > 2 && "@max-5xl:ms-6",
          level > 3 && "@max-5xl:ms-9",
        )}
      >
        {quantity ? (
          <span className="text-xs whitespace-nowrap text-muted tabular-nums @5xl:text-end @5xl:text-sm" dir="ltr">
            {quantity}
            <span className="@5xl:hidden"> × {unitCost}</span>
          </span>
        ) : (
          <span />
        )}
        <span className="hidden text-end text-sm whitespace-nowrap text-muted tabular-nums @5xl:block" dir="ltr">
          {unitCost}
        </span>
        <span
          dir="ltr"
          className={cn(
            "font-display leading-tight font-bold whitespace-nowrap text-navy tabular-nums @5xl:text-end",
            level === 1 ? "text-lg" : level === 4 ? "text-sm" : "text-base",
          )}
        >
          {total}
        </span>
      </div>
      {actions ? (
        <div className="ms-auto flex shrink-0 items-center justify-end gap-1 @5xl:-me-2">{actions}</div>
      ) : null}
    </div>
  );
}

function AddButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <Button size="sm" variant="ghost" className="whitespace-nowrap" onClick={onClick}>
      <Plus className="size-3.5" aria-hidden="true" />
      {label}
    </Button>
  );
}

function DeleteButton({ label, loading, onClick }: { label: string; loading: boolean; onClick: () => void }) {
  return (
    <Button size="sm" variant="ghost" aria-label={label} loading={loading} onClick={onClick}>
      {loading ? null : <Trash2 className="size-4" aria-hidden="true" />}
    </Button>
  );
}

/** A sentence or a form under a row, set at the place of its level. */
function Under({ level, className, children }: { level: 2 | 3 | 4; className?: string; children: ReactNode }) {
  return (
    <div className={cn("border-t border-line px-4 py-3 text-sm @5xl:px-5", className)}>
      <div className={INDENT[level]}>{children}</div>
    </div>
  );
}

function SectionRow({
  bom,
  section,
  rateCatalog,
}: {
  bom: BomDocumentDetail;
  section: BomSection;
  rateCatalog: BomRateCatalogItem[];
}) {
  const t = useTranslations("Bom");
  const money = useBomMoney();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(section.assemblies.length > 0);
  const [adding, setAdding] = useState(false);
  const isDraft = bom.status === "draft";
  const remove = useMutation({
    mutationFn: () => deleteBomSection(section.id),
    onSuccess: () => refreshBom(queryClient, bom.id),
  });
  const Chevron = open ? ChevronDown : ChevronRight;

  return (
    <li className="border-b border-line last:border-b-0">
      <div style={{ borderInlineStart: `5px solid ${section.color_hex || "#7FA6D6"}` }}>
        <Row
          level={1}
          className="bg-canvas py-2.5"
          name={
            <button
              type="button"
              onClick={() => setOpen((value) => !value)}
              className="flex max-w-full min-w-0 items-center gap-2.5 text-start text-navy hover:text-racing"
              aria-expanded={open}
            >
              <Chevron className={cn("size-4 shrink-0", !open && "rtl:rotate-180")} aria-hidden="true" />
              <bdi dir="ltr" className="font-display text-lg leading-none font-bold italic">
                {section.code}
              </bdi>
              <bdi className="min-w-0 text-base font-semibold break-words">{section.name}</bdi>
              <span className="shrink-0 text-xs text-muted">
                ({t("tree.assemblyCount", { count: String(section.assemblies.length) })})
              </span>
            </button>
          }
          total={money(section.total_cost, bom.currency)}
          actions={
            isDraft && (bom.permissions.can_edit_dept || bom.permissions.can_manage) ? (
              <>
                {bom.permissions.can_edit_dept ? (
                  <AddButton
                    label={t("tree.addAssembly")}
                    onClick={() => {
                      setOpen(true);
                      setAdding(true);
                    }}
                  />
                ) : null}
                {bom.permissions.can_manage ? (
                  <DeleteButton
                    label={t("tree.deleteSection", { name: section.name })}
                    loading={remove.isPending}
                    onClick={() => remove.mutate()}
                  />
                ) : null}
              </>
            ) : null
          }
        />
      </div>
      {open ? (
        <>
          {adding ? (
            <Under level={2} className="bg-canvas">
              <AddAssemblyForm bomId={bom.id} sectionId={section.id} onClose={() => setAdding(false)} />
            </Under>
          ) : null}
          {section.assemblies.length === 0 ? (
            <Under level={2} className="text-muted">
              {t("tree.noAssemblies")}
            </Under>
          ) : (
            <ul>
              {section.assemblies.map((assembly) => (
                <AssemblyRow key={assembly.id} bom={bom} assembly={assembly} rateCatalog={rateCatalog} />
              ))}
            </ul>
          )}
        </>
      ) : null}
    </li>
  );
}

function AssemblyRow({
  bom,
  assembly,
  rateCatalog,
}: {
  bom: BomDocumentDetail;
  assembly: BomAssembly;
  rateCatalog: BomRateCatalogItem[];
}) {
  const t = useTranslations("Bom");
  const money = useBomMoney();
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const isDraft = bom.status === "draft";
  const remove = useMutation({
    mutationFn: () => deleteBomAssembly(assembly.id),
    onSuccess: () => refreshBom(queryClient, bom.id),
  });

  return (
    <li className="border-t border-line">
      <Row
        level={2}
        name={
          <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
            <bdi className="font-mono text-xs text-muted" dir="ltr">
              {assembly.code}
            </bdi>
            <bdi className="min-w-0 font-semibold break-words text-navy">{assembly.name}</bdi>
            {assembly.owner_org_unit_name ? (
              <Badge tone="neutral">
                <bdi>{assembly.owner_org_unit_name}</bdi>
              </Badge>
            ) : null}
            {assembly.subsystem_name ? (
              <Badge tone="info">
                <bdi>{assembly.subsystem_name}</bdi>
              </Badge>
            ) : null}
          </div>
        }
        total={money(assembly.total_cost, bom.currency)}
        actions={
          isDraft && (assembly.can_add_line || assembly.can_edit) ? (
            <>
              {assembly.can_add_line ? (
                <AddButton label={t("tree.addLine")} onClick={() => setAdding((value) => !value)} />
              ) : null}
              {assembly.can_edit ? (
                <DeleteButton
                  label={t("tree.deleteAssembly", { name: assembly.name })}
                  loading={remove.isPending}
                  onClick={() => remove.mutate()}
                />
              ) : null}
            </>
          ) : null
        }
      />
      {adding && isDraft && assembly.can_add_line ? (
        <Under level={3} className="bg-canvas">
          <AddLineForm bomId={bom.id} assemblyId={assembly.id} onClose={() => setAdding(false)} />
        </Under>
      ) : null}
      {assembly.lines.length === 0 ? (
        <Under level={3} className="py-2.5 text-muted">
          {t("tree.noLines")}
        </Under>
      ) : (
        <ul>
          {assembly.lines.map((line) => (
            <LineRow
              key={line.id}
              bom={bom}
              line={line}
              rateCatalog={rateCatalog}
              canEditLine={isDraft && assembly.can_add_line}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

function LineRow({
  bom,
  line,
  rateCatalog,
  canEditLine,
}: {
  bom: BomDocumentDetail;
  line: BomLine;
  rateCatalog: BomRateCatalogItem[];
  canEditLine: boolean;
}) {
  const t = useTranslations("Bom");
  const money = useBomMoney();
  const num = useBomNumber();
  const queryClient = useQueryClient();
  const isMade = line.make_or_buy === "m";
  const [expanded, setExpanded] = useState(isMade && line.cost_items.length > 0);
  const [adding, setAdding] = useState(false);
  const remove = useMutation({
    mutationFn: () => deleteBomLine(line.id),
    onSuccess: () => refreshBom(queryClient, bom.id),
  });
  const Chevron = expanded ? ChevronDown : ChevronRight;

  return (
    <li className="border-t border-line">
      <Row
        level={3}
        className="hover:bg-canvas"
        name={
          <div className="relative flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
            {isMade ? (
              <button
                type="button"
                onClick={() => setExpanded((value) => !value)}
                className="-my-1 grid size-7 place-items-center rounded text-muted hover:bg-navy/5 hover:text-ink @5xl:absolute @5xl:-start-8"
                aria-label={t("tree.toggleCostItems", { name: line.name })}
                aria-expanded={expanded}
              >
                <Chevron className={cn("size-4", !expanded && "rtl:rotate-180")} aria-hidden="true" />
              </button>
            ) : null}
            {line.line_code ? (
              <bdi className="font-mono text-xs text-muted" dir="ltr">
                {line.line_code}
              </bdi>
            ) : null}
            <bdi className="min-w-0 font-medium break-words text-ink">{line.name}</bdi>
            <MakeBuyBadge value={line.make_or_buy} />
            {line.needs_review ? (
              <Badge tone="warning">
                <AlertTriangle className="size-3" aria-hidden="true" />
                {t("tree.needsReview")}
              </Badge>
            ) : null}
            {line.stock_available_qty !== null && line.stock_available_qty !== undefined ? (
              <Badge tone="neutral">{t("tree.inStock", { qty: String(line.stock_available_qty) })}</Badge>
            ) : null}
          </div>
        }
        quantity={`${num(line.quantity, 2)} ${line.unit}`}
        unitCost={money(line.unit_cost, bom.currency)}
        total={money(line.extended_cost, bom.currency)}
        actions={
          canEditLine ? (
            <>
              {isMade ? (
                <AddButton
                  label={t("tree.addCostItem")}
                  onClick={() => {
                    setExpanded(true);
                    setAdding(true);
                  }}
                />
              ) : null}
              <DeleteButton
                label={t("tree.deleteLine", { name: line.name })}
                loading={remove.isPending}
                onClick={() => remove.mutate()}
              />
            </>
          ) : null
        }
      />
      {isMade && (expanded || adding) ? (
        <div className="bg-canvas/70">
          {adding && canEditLine ? (
            <Under level={4}>
              <AddCostItemForm
                bomId={bom.id}
                lineId={line.id}
                rateCatalog={rateCatalog}
                onClose={() => setAdding(false)}
              />
            </Under>
          ) : null}
          {line.cost_items.length === 0 ? (
            <Under level={4} className="py-2.5 text-muted">
              {t("tree.noCostItems")}
            </Under>
          ) : (
            <ul>
              {line.cost_items.map((item) => (
                <CostItemRow key={item.id} bomId={bom.id} currency={bom.currency} item={item} canDelete={canEditLine} />
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </li>
  );
}

function CostItemRow({
  bomId,
  currency,
  item,
  canDelete,
}: {
  bomId: number;
  currency: BomCurrency;
  item: BomCostItem;
  canDelete: boolean;
}) {
  const t = useTranslations("Bom");
  const money = useBomMoney();
  const num = useBomNumber();
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => deleteBomCostItem(item.id),
    onSuccess: () => refreshBom(queryClient, bomId),
  });

  return (
    <li className="border-t border-line">
      <Row
        level={4}
        className="@5xl:min-h-10 @5xl:py-1"
        name={
          <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
            <CostTypeBadge type={item.item_type} />
            <bdi className="min-w-0 break-words text-ink">{item.name}</bdi>
          </div>
        }
        quantity={`${num(item.quantity, 3)} ${item.unit}`}
        unitCost={money(item.unit_cost, currency)}
        total={money(item.extended_cost, currency)}
        actions={
          canDelete ? (
            <DeleteButton
              label={t("tree.deleteCostItem", { name: item.name })}
              loading={remove.isPending}
              onClick={() => remove.mutate()}
            />
          ) : null
        }
      />
    </li>
  );
}
