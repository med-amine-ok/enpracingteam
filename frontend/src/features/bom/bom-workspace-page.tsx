"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Boxes,
  Check,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  FileDown,
  FileSpreadsheet,
  GitBranch,
  History,
  Lock,
  Plus,
  RotateCcw,
  Send,
  ShoppingCart,
  Trash2,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import {
  BOM_UNITS,
  COST_ITEM_TYPES,
  MAKE_OR_BUY_OPTIONS,
  approveBom,
  createBomAssembly,
  createBomCostItem,
  createBomLine,
  createBomRevision,
  createBomSection,
  deleteBomAssembly,
  deleteBomCostItem,
  deleteBomLine,
  deleteBomSection,
  downloadBomCsv,
  downloadBomPdf,
  requestBomChanges,
  submitBom,
  type BomAssembly,
  type BomCostItem,
  type BomCurrency,
  type BomDocumentDetail,
  type BomLine,
  type BomRateCatalogItem,
  type BomSection,
  type BomUnit,
  type CostItemType,
  type MakeOrBuy,
} from "./api";
import { BomCompletenessPanel } from "./bom-completeness-panel";
import { BomStatusBadge, CostTypeBadge, MakeBuyBadge, useBomMoney, useBomNumber } from "./bom-parts";
import { BomProcurementPanel } from "./bom-procurement-panel";
import { refreshBom, useBom, useBoms, useRateCatalog } from "./queries";

export function BomWorkspacePage() {
  const t = useTranslations("Bom");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const router = useRouter();
  const queryClient = useQueryClient();
  const money = useBomMoney();
  const num = useBomNumber();
  const { id } = useParams<{ id: string }>();
  const bomId = Number(id);

  const [includeStock, setIncludeStock] = useState(false);
  const [showCompleteness, setShowCompleteness] = useState(false);
  const [showProcurement, setShowProcurement] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [showAddSection, setShowAddSection] = useState(false);
  const [showChangesForm, setShowChangesForm] = useState(false);
  const [changesComment, setChangesComment] = useState("");
  const [exportError, setExportError] = useState("");
  const [exporting, setExporting] = useState<"pdf" | "csv" | null>(null);

  const bomQuery = useBom(bomId, includeStock);
  const bom = bomQuery.data;
  const siblingsQuery = useBoms(bom ? { project: bom.project } : {}, Boolean(bom));
  const rateCatalogQuery = useRateCatalog(
    bom ? { project: bom.project, include_global: true } : {},
    Boolean(bom && bom.status === "draft"),
  );

  const revisions = (siblingsQuery.data ?? [])
    .filter((doc) => bom && doc.code === bom.code)
    .sort((a, b) => b.revision_number - a.revision_number);

  const workflowMutation = useMutation({
    mutationFn: async (action: "submit" | "approve" | "request_changes" | "create_revision") => {
      if (action === "submit") {
        return submitBom(bomId);
      }
      if (action === "approve") {
        return approveBom(bomId);
      }
      if (action === "request_changes") {
        return requestBomChanges(bomId, changesComment.trim());
      }
      return createBomRevision(bomId);
    },
    onSuccess: async (updated, action) => {
      setShowChangesForm(false);
      setChangesComment("");
      await refreshBom(queryClient, bomId);
      if (action === "create_revision" && updated.id !== bomId) {
        router.push(`/bom/${updated.id}`);
      }
    },
  });

  async function handleExport(kind: "pdf" | "csv") {
    if (!bom) {
      return;
    }
    setExportError("");
    setExporting(kind);
    try {
      if (kind === "pdf") {
        await downloadBomPdf(bom.id, `${bom.code}-${bom.revision_label}.pdf`);
      } else {
        await downloadBomCsv(bom.id, `${bom.code}-${bom.revision_label}.csv`);
      }
    } catch (err) {
      setExportError(errorText(err, tErrors));
    } finally {
      setExporting(null);
    }
  }

  if (bomQuery.isError) {
    return (
      <div className="mx-auto max-w-6xl space-y-4">
        <BackLink href="/bom">{t("title")}</BackLink>
        <Alert tone="error">{errorText(bomQuery.error, tErrors)}</Alert>
      </div>
    );
  }
  if (!bom) {
    return (
      <div className="mx-auto max-w-6xl" aria-hidden="true">
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </div>
    );
  }

  const isDraft = bom.status === "draft";
  const perms = bom.permissions;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <BackLink href="/bom">{t("title")}</BackLink>

      {/* Summary Header */}
      <section className="space-y-4 rounded-xl border border-line bg-surface p-5 shadow-card sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <BomStatusBadge status={bom.status} />
              <Badge tone="neutral">
                <bdi dir="ltr">{bom.revision_label}</bdi>
              </Badge>
              <Badge tone="info">{bom.project_name}</Badge>
              <Badge tone="neutral">{bom.currency}</Badge>
            </div>
            <h1 dir="auto" className="text-2xl font-semibold tracking-tight text-ink">
              {bom.title}
            </h1>
            <p className="text-xs text-muted">
              {bom.template_name} · <span dir="ltr">{bom.code}</span>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4 sm:text-end">
            <div>
              <p className="text-xs font-semibold tracking-wider text-muted uppercase">{t("workspace.totalCost")}</p>
              <p className="text-2xl font-semibold text-ink tabular-nums" dir="ltr">
                {money(bom.total_cost, bom.currency)}
              </p>
            </div>
            {bom.template_detail.enable_carbon_footprint ? (
              <div>
                <p className="text-xs font-semibold tracking-wider text-muted uppercase">
                  {t("workspace.totalCarbon")}
                </p>
                <p className="text-lg font-semibold text-ink tabular-nums" dir="ltr">
                  {t("carbonValue", { value: num(bom.total_carbon_kg, 2) })}
                </p>
              </div>
            ) : null}
          </div>
        </div>

        {/* Read-only lock banner */}
        {!isDraft ? (
          <Alert tone="info">
            <span className="inline-flex items-center gap-2">
              <Lock className="size-4 shrink-0" aria-hidden="true" />
              {t("workspace.lockedBanner", { status: t(`status.${bom.status}`) })}
            </span>
          </Alert>
        ) : null}

        {/* Action Bar & Revision Switcher */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
          <div className="flex flex-wrap items-center gap-2">
            {perms.can_submit ? (
              <Button
                size="sm"
                loading={workflowMutation.isPending && workflowMutation.variables === "submit"}
                onClick={() => workflowMutation.mutate("submit")}
              >
                <Send className="size-4" aria-hidden="true" />
                {t("workflow.submit")}
              </Button>
            ) : null}
            {bom.status === "in_review" && perms.can_approve ? (
              <>
                <Button
                  size="sm"
                  loading={workflowMutation.isPending && workflowMutation.variables === "approve"}
                  onClick={() => workflowMutation.mutate("approve")}
                >
                  <Check className="size-4" aria-hidden="true" />
                  {t("workflow.approve")}
                </Button>
                <Button size="sm" variant="secondary" onClick={() => setShowChangesForm((open) => !open)}>
                  <RotateCcw className="size-4" aria-hidden="true" />
                  {t("workflow.requestChanges")}
                </Button>
              </>
            ) : null}
            {perms.can_create_revision ? (
              <Button
                size="sm"
                loading={workflowMutation.isPending && workflowMutation.variables === "create_revision"}
                onClick={() => workflowMutation.mutate("create_revision")}
              >
                <GitBranch className="size-4" aria-hidden="true" />
                {t("workflow.createRevision")}
              </Button>
            ) : null}

            <Button size="sm" variant="secondary" onClick={() => setShowCompleteness((open) => !open)}>
              <ClipboardCheck className="size-4" aria-hidden="true" />
              {t("completeness.button")}
            </Button>

            {perms.can_manage_procurement ? (
              <Button size="sm" variant="secondary" onClick={() => setShowProcurement((open) => !open)}>
                <ShoppingCart className="size-4" aria-hidden="true" />
                {t("procurement.button")}
              </Button>
            ) : null}

            <Button size="sm" variant="ghost" onClick={() => setIncludeStock((v) => !v)} aria-pressed={includeStock}>
              <Boxes className="size-4" aria-hidden="true" />
              {t("workspace.toggleStock")}
            </Button>

            <Button size="sm" variant="ghost" onClick={() => setShowHistory((v) => !v)} aria-pressed={showHistory}>
              <History className="size-4" aria-hidden="true" />
              {t("workflow.historyButton", { count: String(bom.approval_logs.length) })}
            </Button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {revisions.length > 1 ? (
              <select
                aria-label={t("workflow.revisionSwitcher")}
                value={String(bom.id)}
                onChange={(event) => router.push(`/bom/${event.target.value}`)}
                className="rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs font-medium text-ink"
              >
                {revisions.map((rev) => (
                  <option key={rev.id} value={rev.id}>
                    {rev.revision_label} ({t(`status.${rev.status}`)})
                  </option>
                ))}
              </select>
            ) : null}
            <Button size="sm" variant="secondary" loading={exporting === "pdf"} onClick={() => handleExport("pdf")}>
              <FileDown className="size-4" aria-hidden="true" />
              {t("export.pdf")}
            </Button>
            <Button size="sm" variant="secondary" loading={exporting === "csv"} onClick={() => handleExport("csv")}>
              <FileSpreadsheet className="size-4" aria-hidden="true" />
              {t("export.csv")}
            </Button>
          </div>
        </div>

        {showChangesForm ? (
          <form
            className="space-y-3 rounded-lg border border-line bg-canvas p-4"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              if (changesComment.trim()) {
                workflowMutation.mutate("request_changes");
              }
            }}
          >
            <TextField
              label={t("workflow.changesCommentLabel")}
              required
              value={changesComment}
              onChange={(event) => setChangesComment(event.target.value)}
            />
            <div className="flex gap-2">
              <Button type="submit" size="sm" disabled={!changesComment.trim()} loading={workflowMutation.isPending}>
                {t("workflow.confirmChanges")}
              </Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => setShowChangesForm(false)}>
                {t("form.cancel")}
              </Button>
            </div>
          </form>
        ) : null}

        {workflowMutation.isError ? <Alert tone="error">{errorText(workflowMutation.error, tErrors)}</Alert> : null}
        {exportError ? <Alert tone="error">{exportError}</Alert> : null}
      </section>

      {showCompleteness ? <BomCompletenessPanel bomId={bom.id} onClose={() => setShowCompleteness(false)} /> : null}

      {showProcurement ? <BomProcurementPanel bomId={bom.id} onClose={() => setShowProcurement(false)} /> : null}

      {showHistory ? (
        <Card title={t("workflow.historyTitle")}>
          {bom.approval_logs.length === 0 ? (
            <p className="text-sm text-muted">{t("workflow.noHistory")}</p>
          ) : (
            <ol className="divide-y divide-line text-sm">
              {bom.approval_logs.map((log) => (
                <li key={log.id} className="flex flex-wrap items-baseline justify-between gap-2 py-2.5">
                  <div>
                    <span className="font-medium text-ink">
                      {log.from_status ? `${t(`status.${log.from_status}`)} → ` : ""}
                      {t(`status.${log.to_status}`)}
                    </span>
                    <span className="text-muted"> · {log.actor_name}</span>
                    {log.comment ? <p className="text-xs text-muted">{log.comment}</p> : null}
                  </div>
                  <time dateTime={log.created_at} className="text-xs text-muted">
                    {format.dateTime(new Date(log.created_at), {
                      dateStyle: "medium",
                      timeStyle: "short",
                      numberingSystem: "latn",
                    })}
                  </time>
                </li>
              ))}
            </ol>
          )}
        </Card>
      ) : null}

      {/* 4-Level Interactive BOM Tree */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-ink">
            {t("workspace.structureTitle", { count: String(bom.sections.length) })}
          </h2>
          {isDraft && perms.can_manage && !showAddSection ? (
            <Button size="sm" variant="secondary" onClick={() => setShowAddSection(true)}>
              <Plus className="size-4" aria-hidden="true" />
              {t("tree.addSection")}
            </Button>
          ) : null}
        </div>

        {showAddSection ? <AddSectionForm bomId={bom.id} onClose={() => setShowAddSection(false)} /> : null}

        {bom.sections.length === 0 ? (
          <div className="grid place-items-center gap-2 rounded-xl border border-dashed border-line px-6 py-12 text-center">
            <p className="text-sm text-muted">{t("tree.noSections")}</p>
          </div>
        ) : (
          <div className="space-y-4">
            {bom.sections.map((section) => (
              <SectionCard key={section.id} bom={bom} section={section} rateCatalog={rateCatalogQuery.data ?? []} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function AddSectionForm({ bomId, onClose }: { bomId: number; onClose: () => void }) {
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
      className="space-y-3 rounded-xl border border-navy/30 bg-surface p-4 shadow-card"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (code.trim() && name.trim()) {
          save.mutate();
        }
      }}
    >
      <h3 className="text-sm font-semibold text-ink">{t("tree.newSectionTitle")}</h3>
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

function SectionCard({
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
  const [addingAsm, setAddingAsm] = useState(false);

  const isDraft = bom.status === "draft";
  const delSection = useMutation({
    mutationFn: () => deleteBomSection(section.id),
    onSuccess: () => refreshBom(queryClient, bom.id),
  });

  return (
    <article className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
      <div
        className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-canvas px-4 py-3"
        style={{ borderInlineStart: `4px solid ${section.color_hex || "#7FA6D6"}` }}
      >
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="flex min-w-0 items-center gap-2 text-start font-semibold text-ink"
          aria-expanded={open}
        >
          {open ? <ChevronDown className="size-4 shrink-0" /> : <ChevronRight className="size-4 shrink-0" />}
          <Badge tone="neutral">
            <bdi dir="ltr">{section.code}</bdi>
          </Badge>
          <span className="truncate">{section.name}</span>
          <span className="text-xs font-normal text-muted">
            ({t("tree.assemblyCount", { count: String(section.assemblies.length) })})
          </span>
        </button>

        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-ink tabular-nums" dir="ltr">
            {money(section.total_cost, bom.currency)}
          </span>
          {isDraft && bom.permissions.can_edit_dept ? (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setOpen(true);
                setAddingAsm(true);
              }}
            >
              <Plus className="size-3.5" aria-hidden="true" />
              {t("tree.addAssembly")}
            </Button>
          ) : null}
          {isDraft && bom.permissions.can_manage ? (
            <Button
              size="sm"
              variant="ghost"
              aria-label={t("tree.deleteSection", { name: section.name })}
              loading={delSection.isPending}
              onClick={() => delSection.mutate()}
            >
              <Trash2 className="size-3.5" aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      </div>

      {open ? (
        <div className="space-y-3 p-4">
          {addingAsm ? (
            <AddAssemblyForm bomId={bom.id} sectionId={section.id} onClose={() => setAddingAsm(false)} />
          ) : null}
          {section.assemblies.length === 0 ? (
            <p className="text-xs text-muted">{t("tree.noAssemblies")}</p>
          ) : (
            section.assemblies.map((asm) => (
              <AssemblyBlock key={asm.id} bom={bom} assembly={asm} rateCatalog={rateCatalog} />
            ))
          )}
        </div>
      ) : null}
    </article>
  );
}

function AddAssemblyForm({ bomId, sectionId, onClose }: { bomId: number; sectionId: number; onClose: () => void }) {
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
      className="space-y-3 rounded-lg border border-line bg-canvas p-3"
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

function AssemblyBlock({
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
  const [addingLine, setAddingLine] = useState(false);

  const isDraft = bom.status === "draft";
  const delAsm = useMutation({
    mutationFn: () => deleteBomAssembly(assembly.id),
    onSuccess: () => refreshBom(queryClient, bom.id),
  });

  return (
    <div className="rounded-lg border border-line bg-canvas/40">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-mono text-xs text-muted" dir="ltr">
            {assembly.code}
          </span>
          <span className="font-semibold text-ink">{assembly.name}</span>
          {assembly.owner_org_unit_name ? <Badge tone="neutral">{assembly.owner_org_unit_name}</Badge> : null}
          {assembly.subsystem_name ? <Badge tone="info">{assembly.subsystem_name}</Badge> : null}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-ink tabular-nums" dir="ltr">
            {money(assembly.total_cost, bom.currency)}
          </span>
          {isDraft && assembly.can_add_line ? (
            <Button size="sm" variant="ghost" onClick={() => setAddingLine((v) => !v)}>
              <Plus className="size-3.5" aria-hidden="true" />
              {t("tree.addLine")}
            </Button>
          ) : null}
          {isDraft && assembly.can_edit ? (
            <Button
              size="sm"
              variant="ghost"
              aria-label={t("tree.deleteAssembly", { name: assembly.name })}
              loading={delAsm.isPending}
              onClick={() => delAsm.mutate()}
            >
              <Trash2 className="size-3.5" aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      </div>

      {addingLine && isDraft && assembly.can_add_line ? (
        <AddLineForm bomId={bom.id} assemblyId={assembly.id} onClose={() => setAddingLine(false)} />
      ) : null}

      {assembly.lines.length === 0 ? (
        <p className="px-3 py-2 text-xs text-muted">{t("tree.noLines")}</p>
      ) : (
        <div className="divide-y divide-line">
          {assembly.lines.map((line) => (
            <LineRow
              key={line.id}
              bom={bom}
              line={line}
              rateCatalog={rateCatalog}
              canEditLine={isDraft && assembly.can_add_line}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function AddLineForm({ bomId, assemblyId, onClose }: { bomId: number; assemblyId: number; onClose: () => void }) {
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
      className="space-y-3 border-b border-line bg-surface p-3"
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
  const [expanded, setExpanded] = useState(line.make_or_buy === "m" && line.cost_items.length > 0);
  const [addingCostItem, setAddingCostItem] = useState(false);

  const isMade = line.make_or_buy === "m";

  const delLine = useMutation({
    mutationFn: () => deleteBomLine(line.id),
    onSuccess: () => refreshBom(queryClient, bom.id),
  });

  return (
    <div className="bg-surface px-3 py-2.5 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          {isMade ? (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="text-muted hover:text-ink"
              aria-label={t("tree.toggleCostItems", { name: line.name })}
              aria-expanded={expanded}
            >
              {expanded ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
            </button>
          ) : null}
          {line.line_code ? (
            <span className="font-mono text-xs text-muted" dir="ltr">
              {line.line_code}
            </span>
          ) : null}
          <span className="font-medium text-ink">
            <bdi>{line.name}</bdi>
          </span>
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

        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs text-muted tabular-nums" dir="ltr">
            {num(line.quantity, 2)} {line.unit} × {money(line.unit_cost, bom.currency)}
          </span>
          <span className="font-semibold text-ink tabular-nums" dir="ltr">
            {money(line.extended_cost, bom.currency)}
          </span>
          {canEditLine && isMade ? (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setExpanded(true);
                setAddingCostItem(true);
              }}
            >
              <Plus className="size-3.5" aria-hidden="true" />
              {t("tree.addCostItem")}
            </Button>
          ) : null}
          {canEditLine ? (
            <Button
              size="sm"
              variant="ghost"
              aria-label={t("tree.deleteLine", { name: line.name })}
              loading={delLine.isPending}
              onClick={() => delLine.mutate()}
            >
              <Trash2 className="size-3.5" aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      </div>

      {isMade && (expanded || addingCostItem) ? (
        <div className="ms-6 mt-2 space-y-2 border-s-2 border-line ps-3">
          {addingCostItem && canEditLine ? (
            <AddCostItemForm
              bomId={bom.id}
              lineId={line.id}
              rateCatalog={rateCatalog}
              onClose={() => setAddingCostItem(false)}
            />
          ) : null}
          {line.cost_items.length === 0 ? (
            <p className="text-xs text-muted">{t("tree.noCostItems")}</p>
          ) : (
            <ul className="divide-y divide-line text-xs">
              {line.cost_items.map((ci) => (
                <CostItemRow
                  key={ci.id}
                  bomId={bom.id}
                  currency={bom.currency}
                  item={ci}
                  canDelete={canEditLine}
                />
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}

function AddCostItemForm({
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
      className="space-y-3 rounded-lg border border-line bg-canvas p-3"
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

  const del = useMutation({
    mutationFn: () => deleteBomCostItem(item.id),
    onSuccess: () => refreshBom(queryClient, bomId),
  });

  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <CostTypeBadge type={item.item_type} />
        <span className="font-medium text-ink">{item.name}</span>
      </div>
      <div className="flex items-center gap-3">
        <span className="text-muted tabular-nums" dir="ltr">
          {num(item.quantity, 3)} {item.unit} × {money(item.unit_cost, currency)}
        </span>
        <span className="font-semibold text-ink tabular-nums" dir="ltr">
          {money(item.extended_cost, currency)}
        </span>
        {canDelete ? (
          <Button
            size="sm"
            variant="ghost"
            aria-label={t("tree.deleteCostItem", { name: item.name })}
            loading={del.isPending}
            onClick={() => del.mutate()}
          >
            <Trash2 className="size-3.5" aria-hidden="true" />
          </Button>
        ) : null}
      </div>
    </li>
  );
}
