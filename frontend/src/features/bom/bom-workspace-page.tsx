"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Boxes,
  Check,
  ClipboardCheck,
  FileDown,
  FileSpreadsheet,
  GitBranch,
  History,
  Lock,
  RotateCcw,
  Send,
  ShoppingCart,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { TextField } from "@/components/ui/text-field";
import { useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { approveBom, createBomRevision, downloadBomCsv, downloadBomPdf, requestBomChanges, submitBom } from "./api";
import { BomCompletenessPanel } from "./bom-completeness-panel";
import { BomStatusBadge, useBomMoney, useBomNumber } from "./bom-parts";
import { BomProcurementPanel } from "./bom-procurement-panel";
import { BomTree } from "./bom-tree";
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
      <PageShell>
        <BackLink href="/bom">{t("title")}</BackLink>
        <Alert tone="error">{errorText(bomQuery.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!bom) {
    return (
      <PageShell>
        <BackLink href="/bom">{t("title")}</BackLink>
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </PageShell>
    );
  }

  const isDraft = bom.status === "draft";
  const perms = bom.permissions;
  const figures = [
    { key: "cost", label: t("workspace.totalCost"), value: money(bom.total_cost, bom.currency) },
    ...(bom.template_detail.enable_carbon_footprint
      ? [
          {
            key: "carbon",
            label: t("workspace.totalCarbon"),
            value: t("carbonValue", { value: num(bom.total_carbon_kg, 2) }),
          },
        ]
      : []),
  ];
  const views = [
    {
      key: "completeness",
      icon: ClipboardCheck,
      label: t("completeness.button"),
      on: showCompleteness,
      toggle: setShowCompleteness,
    },
    ...(perms.can_manage_procurement
      ? [
          {
            key: "procurement",
            icon: ShoppingCart,
            label: t("procurement.button"),
            on: showProcurement,
            toggle: setShowProcurement,
          },
        ]
      : []),
    { key: "stock", icon: Boxes, label: t("workspace.toggleStock"), on: includeStock, toggle: setIncludeStock },
    {
      key: "history",
      icon: History,
      label: t("workflow.historyButton", { count: String(bom.approval_logs.length) }),
      on: showHistory,
      toggle: setShowHistory,
    },
  ];

  return (
    <PageShell>
      <BackLink href="/bom">{t("title")}</BackLink>

      <PageHeader
        eyebrow={bom.project_name}
        title={<bdi className="block break-words rtl:text-right">{bom.title}</bdi>}
      >
        <div className="flex flex-wrap items-center gap-2">
          {bom.status === "in_review" && perms.can_approve ? (
            <Button variant="secondary" aria-expanded={showChangesForm} onClick={() => setShowChangesForm((v) => !v)}>
              <RotateCcw className="size-4" aria-hidden="true" />
              {t("workflow.requestChanges")}
            </Button>
          ) : null}
          {perms.can_submit ? (
            <Button
              loading={workflowMutation.isPending && workflowMutation.variables === "submit"}
              onClick={() => workflowMutation.mutate("submit")}
            >
              <Send className="size-4 rtl:-scale-x-100" aria-hidden="true" />
              {t("workflow.submit")}
            </Button>
          ) : null}
          {bom.status === "in_review" && perms.can_approve ? (
            <Button
              loading={workflowMutation.isPending && workflowMutation.variables === "approve"}
              onClick={() => workflowMutation.mutate("approve")}
            >
              <Check className="size-4" aria-hidden="true" />
              {t("workflow.approve")}
            </Button>
          ) : null}
          {perms.can_create_revision ? (
            <Button
              loading={workflowMutation.isPending && workflowMutation.variables === "create_revision"}
              onClick={() => workflowMutation.mutate("create_revision")}
            >
              <GitBranch className="size-4" aria-hidden="true" />
              {t("workflow.createRevision")}
            </Button>
          ) : null}
        </div>
      </PageHeader>

      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-muted">
        <BomStatusBadge status={bom.status} />
        <Badge tone="neutral">
          <bdi dir="ltr">{bom.revision_label}</bdi>
        </Badge>
        <span>
          <bdi dir="ltr" className="font-mono text-xs break-all">
            {bom.code}
          </bdi>
          {" · "}
          <bdi>{bom.template_name}</bdi>
        </span>
      </div>

      {workflowMutation.isError ? <Alert tone="error">{errorText(workflowMutation.error, tErrors)}</Alert> : null}

      {showChangesForm ? (
        <form
          className="space-y-3 rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5"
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
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="sm" disabled={!changesComment.trim()} loading={workflowMutation.isPending}>
              {t("workflow.confirmChanges")}
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setShowChangesForm(false)}>
              {t("form.cancel")}
            </Button>
          </div>
        </form>
      ) : null}

      {!isDraft ? (
        <Alert tone="info">
          <span className="inline-flex items-start gap-2">
            <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            {t("workspace.lockedBanner", { status: t(`status.${bom.status}`) })}
          </span>
        </Alert>
      ) : null}

      <section className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
        <div className="flex flex-wrap items-stretch gap-px bg-line">
          <dl className="flex min-w-0 flex-1 basis-80 flex-wrap gap-px">
            {figures.map(({ key, label, value }) => (
              <div key={key} className="min-w-0 flex-1 basis-40 bg-surface px-4 py-3.5 sm:px-5">
                <dt className="eyebrow">{label}</dt>
                <dd
                  dir="ltr"
                  className="mt-1.5 font-display text-2xl leading-none font-bold whitespace-nowrap text-navy tabular-nums sm:text-3xl rtl:text-right rtl:text-xl sm:rtl:text-2xl"
                >
                  {value}
                </dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-1 basis-72 flex-wrap items-center gap-2 bg-surface px-4 py-3.5 sm:px-5 xl:flex-none">
            {revisions.length > 1 ? (
              <select
                aria-label={t("workflow.revisionSwitcher")}
                value={String(bom.id)}
                onChange={(event) => router.push(`/bom/${event.target.value}`)}
                className="h-9 rounded-md border border-line bg-surface px-2.5 text-sm font-medium text-ink shadow-xs focus:border-navy focus:ring-3 focus:ring-navy/10 focus:outline-none"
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
        <div
          role="group"
          aria-label={t("workspace.view")}
          className="flex flex-wrap gap-1 border-t border-line bg-canvas px-2 py-2 sm:px-3"
        >
          {views.map(({ key, icon: Icon, label, on, toggle }) => (
            <button
              key={key}
              type="button"
              aria-pressed={on}
              onClick={() => toggle((value) => !value)}
              className={cn(
                "inline-flex min-h-9 items-center gap-2 rounded-md px-3 text-sm font-semibold transition-colors",
                on ? "bg-navy text-white" : "text-muted hover:bg-navy/5 hover:text-ink",
              )}
            >
              <Icon className="size-4 shrink-0" aria-hidden="true" />
              {label}
            </button>
          ))}
        </div>
      </section>

      {exportError ? <Alert tone="error">{exportError}</Alert> : null}

      {showCompleteness ? <BomCompletenessPanel bomId={bom.id} onClose={() => setShowCompleteness(false)} /> : null}
      {showProcurement ? <BomProcurementPanel bomId={bom.id} onClose={() => setShowProcurement(false)} /> : null}

      {showHistory ? (
        <Card flush title={t("workflow.historyTitle")}>
          {bom.approval_logs.length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("workflow.noHistory")}</p>
          ) : (
            <ol className="divide-y divide-line text-sm">
              {bom.approval_logs.map((log) => (
                <li
                  key={log.id}
                  className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 px-4 py-3 sm:px-5"
                >
                  <div className="min-w-0">
                    <p>
                      <span className="font-semibold text-navy">
                        {log.from_status ? (
                          <>
                            {t(`status.${log.from_status}`)}
                            <span aria-hidden="true" className="inline-block rtl:-scale-x-100">
                              &nbsp;→&nbsp;
                            </span>
                          </>
                        ) : null}
                        {t(`status.${log.to_status}`)}
                      </span>
                      <span className="text-muted">
                        {" · "}
                        <bdi>{log.actor_name}</bdi>
                      </span>
                    </p>
                    {log.comment ? (
                      <p dir="auto" className="break-words text-muted rtl:text-right">
                        {log.comment}
                      </p>
                    ) : null}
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

      <BomTree bom={bom} rateCatalog={rateCatalogQuery.data ?? []} />
    </PageShell>
  );
}
