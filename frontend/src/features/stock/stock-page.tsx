"use client";

import { Boxes, ChevronRight, MapPin, Plus, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonClassName } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { normalizeText } from "@/features/members/search";
import { PART_CATEGORIES, type PartCategory } from "@/features/purchasing/api";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import type { StockItem } from "./api";
import { useStock, useStockSummary } from "./queries";
import { StockGauge, StockLevelBadge, StockTabs } from "./stock-parts";

function matches(item: StockItem, words: string[]) {
  const text = normalizeText([item.part.name, item.part.reference, item.location].join(" "));
  return words.every((word) => text.includes(word));
}

/** The stock: where each part is and how many are left, the low lines first. */
export function StockPage() {
  const t = useTranslations("Stock");
  const tShell = useTranslations("Shell");
  const tPurchasing = useTranslations("Purchasing");
  const tErrors = useTranslations("Errors");
  const summary = useStockSummary();
  const [scope, setScope] = useState<"all" | "low">("all");
  const [category, setCategory] = useState<PartCategory | "">("");
  const [query, setQuery] = useState("");
  const stock = useStock(scope === "low" ? { low: true } : {});
  const words = normalizeText(useDeferredValue(query)).split(/\s+/).filter(Boolean);
  const shown = stock.data?.filter((item) => matches(item, words) && (!category || item.part.category === category));

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("intro")}>
        {summary.data?.can_manage ? (
          <Link href="/stock/new" className={buttonClassName("primary", "md")}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newLine")}
          </Link>
        ) : null}
      </PageHeader>
      <StockTabs current="lines" />

      <div className="flex flex-wrap items-end gap-3">
        <Segmented
          label={t("scopeLabel")}
          value={scope}
          onChange={setScope}
          options={[
            { value: "all", label: t("all"), count: summary.data?.lines },
            { value: "low", label: t("low"), count: summary.data?.low, attention: !!summary.data?.low },
          ]}
        />
        <div className="min-w-0 flex-1 basis-40">
          <TextField
            label={t("searchLabel")}
            type="search"
            icon={<Search />}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("searchPlaceholder")}
          />
        </div>
        <div className="w-full sm:w-60">
          <SelectField
            label={t("category")}
            value={category}
            onChange={(event) => setCategory(event.target.value as PartCategory | "")}
          >
            <option value="">{t("allCategories")}</option>
            {PART_CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {tPurchasing(`category.${value}`)}
              </option>
            ))}
          </SelectField>
        </div>
      </div>

      {stock.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(stock.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => stock.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !shown ? (
        <div className="space-y-2" aria-hidden="true">
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className="h-16 animate-pulse rounded-lg border border-line bg-surface" />
          ))}
        </div>
      ) : shown.length === 0 ? (
        <EmptyState
          icon={<Boxes />}
          title={words.length || category ? t("noMatch") : scope === "low" ? t("noneLow") : t("empty")}
        />
      ) : (
        <section
          aria-label={t("tabs.lines")}
          className="@container overflow-hidden rounded-lg border border-line bg-surface shadow-card"
        >
          <div
            aria-hidden="true"
            className={cn(
              "hidden border-b border-line bg-canvas px-5 py-3 text-xs font-semibold text-muted @4xl:grid",
              COLUMNS,
            )}
          >
            <span>{tPurchasing("columns.part")}</span>
            <span>{t("category")}</span>
            <span>{t("panels.location")}</span>
            <span>{t("levelColumn")}</span>
            <span className="text-end">{t("panels.quantity")}</span>
            <span />
          </div>
          <ul className="divide-y divide-line">
            {shown.map((item) => (
              <StockRow key={item.id} item={item} />
            ))}
          </ul>
        </section>
      )}
    </PageShell>
  );
}

/** The columns of the list, from the place of a large screen. */
const COLUMNS =
  "@4xl:grid-cols-[minmax(0,2fr)_minmax(0,1.2fr)_minmax(0,1.4fr)_minmax(0,1.7fr)_6rem_1rem] @4xl:items-center @4xl:gap-x-5";

function StockRow({ item }: { item: StockItem }) {
  const t = useTranslations("Stock");
  const tPurchasing = useTranslations("Purchasing");
  return (
    <li
      className={cn(
        "relative grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1 px-4 py-3.5 transition-colors hover:bg-canvas sm:px-5 @4xl:py-3",
        "@xl:grid-cols-[minmax(0,1fr)_14rem_5.5rem]",
        COLUMNS,
      )}
    >
      {/* The whole row opens the line (the link covers it). */}
      <p className="min-w-0 leading-snug break-words">
        <Link
          href={`/stock/${item.id}`}
          className="text-sm font-semibold text-navy after:absolute after:inset-0 hover:text-racing"
        >
          <bdi>{item.part.name}</bdi>
        </Link>
      </p>
      <p className="col-start-1 min-w-0 text-sm break-words text-muted @4xl:col-start-auto @4xl:text-ink">
        {[tPurchasing(`category.${item.part.category}`), item.part.reference].filter(Boolean).join(" · ")}
      </p>
      <p className="col-start-1 flex min-w-0 items-start gap-1.5 text-sm text-muted @4xl:col-start-auto @4xl:text-ink">
        <MapPin className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
        <bdi className="min-w-0 break-words rtl:text-right">{item.location || t("noPlace")}</bdi>
      </p>
      {/* Under the rest on a phone, beside it from a larger place, in its own column on a large screen. */}
      <div className="col-span-2 mt-1 flex min-w-0 items-center gap-3 @xl:col-span-1 @xl:col-start-2 @xl:row-span-3 @xl:row-start-1 @xl:mt-0 @4xl:col-start-auto @4xl:row-span-1 @4xl:row-start-auto">
        <div className="min-w-0 flex-1 space-y-0.5">
          <StockGauge quantity={item.quantity_available} threshold={item.min_threshold} low={item.is_low} />
          <p className="text-xs text-muted">{t("threshold", { threshold: String(item.min_threshold) })}</p>
        </div>
        <span className="flex min-w-16 shrink-0 justify-end empty:hidden @xl:empty:block">
          <StockLevelBadge quantity={item.quantity_available} low={item.is_low} />
        </span>
      </div>
      <p className="col-start-2 row-span-3 row-start-1 text-end @xl:col-start-3 @xl:self-center @4xl:col-start-auto @4xl:row-span-1 @4xl:row-start-auto">
        {/* "12 bobines" in this order in Arabic too. */}
        <span dir="ltr" className="inline-block">
          <span className="font-display text-2xl leading-none font-bold text-navy tabular-nums">
            {String(item.quantity_available)}
          </span>
          {item.unit && item.unit !== "pcs" ? <span className="ms-1 text-xs text-muted">{item.unit}</span> : null}
        </span>
      </p>
      <ChevronRight className="hidden size-4 text-subtle @4xl:block rtl:rotate-180" aria-hidden="true" />
    </li>
  );
}
