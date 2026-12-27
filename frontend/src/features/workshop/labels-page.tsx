"use client";

import { Printer, QrCode, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useDeferredValue, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { CATEGORIES, LABELS_AT_ONCE, type EquipmentCategory, type EquipmentLabel } from "./api";
import { useEquipmentList, useLabels, useWorkshopRights } from "./queries";

/** The labels of an A4 sheet of stickers of 70 × 37 mm, 3 across and 8 down. */
const PER_SHEET = 24;

/** The labels stuck on the equipment: choose the items, look, print (the equipment managers). */
export function LabelsPage() {
  const t = useTranslations("Workshop");
  const tShell = useTranslations("Shell");
  const rights = useWorkshopRights();
  return (
    <PageShell>
      <BackLink href="/workshop">{t("title")}</BackLink>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("labels.title")} description={t("labels.intro")} />
      {rights.isPending ? (
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      ) : rights.data?.manage ? (
        <LabelsToPrint />
      ) : (
        <Alert tone="info">{t("managersOnly")}</Alert>
      )}
    </PageShell>
  );
}

function LabelsToPrint() {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const asked = useSearchParams().get("ids") ?? "";
  const [chosen, setChosen] = useState(() =>
    [...new Set(asked.split(",").map(Number))].filter((id) => Number.isInteger(id) && id > 0).slice(0, LABELS_AT_ONCE),
  );
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<EquipmentCategory | "">("");
  const words = useDeferredValue(query.trim());
  const items = useEquipmentList({ ...(words ? { q: words } : {}), ...(category ? { category } : {}) });
  const labels = useLabels(chosen);
  const shown = items.data?.map((item) => item.id) ?? [];
  const missing = shown.filter((id) => !chosen.includes(id));
  const full = chosen.length >= LABELS_AT_ONCE;
  // While other labels are on their way, those on screen are the previous ones.
  const ready = chosen.length > 0 && labels.data !== undefined && !labels.isPlaceholderData;

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
      <Card
        flush
        title={t("labels.choose")}
        badge={<span className="text-sm text-muted">{t("labels.chosen", { count: chosen.length })}</span>}
      >
        <div className="grid gap-3 border-b border-line bg-canvas p-4 sm:grid-cols-2 sm:px-5">
          <TextField
            label={t("search")}
            type="search"
            icon={<Search />}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <SelectField
            label={t("categoryLabel")}
            value={category}
            onChange={(event) => setCategory(event.target.value as EquipmentCategory | "")}
          >
            <option value="">{t("allCategories")}</option>
            {CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {t(`category.${value}`)}
              </option>
            ))}
          </SelectField>
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <Button
              size="sm"
              variant="secondary"
              disabled={missing.length === 0 || full}
              onClick={() => setChosen([...chosen, ...missing].slice(0, LABELS_AT_ONCE))}
            >
              {t("labels.chooseAll")}
            </Button>
            <Button size="sm" variant="ghost" disabled={chosen.length === 0} onClick={() => setChosen([])}>
              {t("labels.chooseNone")}
            </Button>
          </div>
          {full ? (
            <p className="text-xs text-muted sm:col-span-2">{t("labels.most", { count: LABELS_AT_ONCE })}</p>
          ) : null}
        </div>
        {items.isError ? (
          <div className="p-4 sm:p-5">
            <Alert tone="error">{errorText(items.error, tErrors)}</Alert>
          </div>
        ) : !items.data ? (
          <div className="p-4 sm:p-5">
            <LinesPlaceholder lines={5} />
          </div>
        ) : items.data.length === 0 ? (
          <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("empty")}</p>
        ) : (
          <ul className="max-h-[32rem] divide-y divide-line overflow-y-auto">
            {items.data.map((item) => {
              const checked = chosen.includes(item.id);
              return (
                <li key={item.id}>
                  <label className="flex cursor-pointer items-start gap-3 px-4 py-3 text-sm hover:bg-canvas sm:px-5">
                    <input
                      type="checkbox"
                      className="mt-0.5 size-4 shrink-0 accent-navy"
                      checked={checked}
                      disabled={full && !checked}
                      onChange={() => setChosen(checked ? chosen.filter((id) => id !== item.id) : [...chosen, item.id])}
                    />
                    <span className="min-w-0 flex-1">
                      <bdi className="block font-medium break-words text-ink rtl:text-right">{item.name}</bdi>{" "}
                      <span className="block text-xs text-muted">
                        <bdi dir="ltr">{item.code}</bdi> · {t(`category.${item.category}`)}
                        {item.location ? (
                          <>
                            {" "}
                            · <bdi>{item.location}</bdi>
                          </>
                        ) : null}
                      </span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <Card title={t("labels.preview")}>
        <div className="space-y-4">
          {labels.isError ? <Alert tone="error">{errorText(labels.error, tErrors)}</Alert> : null}
          {chosen.length === 0 ? (
            <EmptyState icon={<QrCode />} title={t("labels.none")} />
          ) : labels.data ? (
            <>
              {labels.data.printable ? null : (
                <Alert tone="error">{t("labels.notPrintable", { site: labels.data.site })}</Alert>
              )}
              <p className="text-sm text-muted">
                {t("labels.site")}{" "}
                <bdi dir="ltr" className="block font-medium break-words text-ink rtl:text-right">
                  {labels.data.site}
                </bdi>
              </p>
              <Button disabled={!ready || !labels.data.printable} onClick={() => window.print()}>
                <Printer className="size-4" aria-hidden="true" />
                {t("labels.print", { count: chosen.length })}
              </Button>
              <p className="text-xs text-muted">
                {t("labels.paper", { sheets: Math.ceil(chosen.length / PER_SHEET), perSheet: PER_SHEET })}
              </p>
              <ul
                aria-label={t("labels.preview")}
                className="flex max-h-[40rem] flex-wrap gap-3 overflow-y-auto print:hidden"
              >
                {labels.data.labels.map((label) => (
                  <li key={label.id} className="rounded-md border border-line bg-white">
                    <Label label={label} />
                  </li>
                ))}
              </ul>
              {ready && labels.data.printable ? <PrintedSheets labels={labels.data.labels} /> : null}
            </>
          ) : labels.isError ? null : (
            <LinesPlaceholder lines={4} />
          )}
        </div>
      </Card>
    </div>
  );
}

/** A label of 70 × 37 mm: the QR code, the short code, the name, what it is and where it belongs. */
function Label({ label }: { label: EquipmentLabel }) {
  const t = useTranslations("Workshop");
  const quiet = 4; // the white border a QR code needs to be read
  const side = label.qr_size + 2 * quiet;
  return (
    <div className="flex h-[37mm] w-[70mm] max-w-full items-center gap-[2mm] overflow-hidden px-[3mm] text-black">
      <svg
        viewBox={`${-quiet} ${-quiet} ${side} ${side}`}
        shapeRendering="crispEdges"
        role="img"
        aria-label={t("labels.qrOf", { name: label.name })}
        className="size-[31mm] shrink-0 bg-white"
      >
        <path d={label.qr_path} fill="black" />
      </svg>
      <div className="min-w-0 flex-1 space-y-[1mm] leading-tight">
        <p dir="ltr" className="font-display text-[13pt] leading-none font-bold rtl:text-right">
          {label.code}
        </p>
        <p dir="auto" className="line-clamp-3 text-[8.5pt] font-semibold break-words rtl:text-right">
          {label.name}
        </p>
        <p className="line-clamp-2 text-[7pt] break-words">
          {t(`category.${label.category}`)}
          {label.location ? (
            <>
              {" "}
              · <bdi>{label.location}</bdi>
            </>
          ) : null}
        </p>
      </div>
    </div>
  );
}

/** What the printer receives instead of the page: A4 sheets. Taken out of the document when the page is left (it
 * may stay there hidden), so that no other page is printed that way. */
function PrintedSheets({ labels }: { labels: readonly EquipmentLabel[] }) {
  const [host] = useState(() => {
    const element = document.createElement("div");
    element.className = "label-sheets";
    return element;
  });
  useEffect(() => {
    document.body.append(host);
    return () => host.remove();
  }, [host]);
  const sheets = Array.from({ length: Math.ceil(labels.length / PER_SHEET) }, (_, index) =>
    labels.slice(index * PER_SHEET, (index + 1) * PER_SHEET),
  );
  return createPortal(
    <>
      <style>{`
        .label-sheets { display: none; }
        @media print {
          @page { size: A4 portrait; margin: 0; }
          body > *:not(.label-sheets) { display: none !important; }
          .label-sheets { display: block; }
        }
      `}</style>
      {sheets.map((sheet, index) => (
        <div
          key={index}
          aria-hidden="true"
          className={cn(
            "grid h-[296mm] w-[210mm] grid-cols-[repeat(3,70mm)] grid-rows-[repeat(8,37mm)] overflow-hidden",
            index > 0 && "break-before-page",
          )}
        >
          {sheet.map((label) => (
            <div key={label.id} className="outline-[0.1mm] outline-[#ccc] outline-dashed">
              <Label label={label} />
            </div>
          ))}
        </div>
      ))}
    </>,
    host,
  );
}
