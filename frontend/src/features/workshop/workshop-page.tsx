"use client";

import { MapPin, Plus, Search, Wrench } from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonClassName } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { CATEGORIES, STATUSES, type Equipment, type EquipmentCategory, type EquipmentStatus } from "./api";
import { useEquipmentList, useWorkshopRights } from "./queries";
import { CategoryIcon, EquipmentRules, EquipmentStatusBadge, WorkshopTabs } from "./workshop-parts";

/** The workshop's machines and tools: search, category, status. */
export function WorkshopPage() {
  const t = useTranslations("Workshop");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const rights = useWorkshopRights();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<EquipmentCategory | "">("");
  const [status, setStatus] = useState<EquipmentStatus | "">("");
  const words = useDeferredValue(query.trim());
  const items = useEquipmentList({
    ...(words ? { q: words } : {}),
    ...(category ? { category } : {}),
    ...(status ? { status } : {}),
  });

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("intro")}>
        {rights.data?.manage ? (
          <Link href="/workshop/new" className={buttonClassName("primary", "md")}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newEquipment")}
          </Link>
        ) : null}
      </PageHeader>
      <WorkshopTabs current="equipment" />
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1 max-sm:basis-full">
          <TextField
            label={t("search")}
            type="search"
            icon={<Search />}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </div>
        <div className="min-w-0 flex-1 sm:max-w-56">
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
        </div>
        <div className="min-w-0 flex-1 sm:max-w-48">
          <SelectField
            label={t("statusLabel")}
            value={status}
            onChange={(event) => setStatus(event.target.value as EquipmentStatus | "")}
          >
            <option value="">{t("allStatuses")}</option>
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {t(`status.${value}`)}
              </option>
            ))}
          </SelectField>
        </div>
      </div>
      {items.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(items.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => items.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !items.data ? (
        <div className={GRID} aria-hidden="true">
          {Array.from({ length: 6 }, (_, index) => (
            <div key={index} className="h-40 animate-pulse rounded-lg border border-line bg-surface" />
          ))}
        </div>
      ) : items.data.length === 0 ? (
        <EmptyState icon={<Wrench />} title={t("empty")} />
      ) : (
        <ul className={GRID}>
          {items.data.map((item) => (
            <EquipmentCard key={item.id} item={item} />
          ))}
        </ul>
      )}
    </PageShell>
  );
}

const GRID = "grid gap-4 sm:grid-cols-2 xl:grid-cols-3";

/** The line on top of a card repeats its state, always written beside the name too. */
const STATUS_LINES: Record<EquipmentStatus, string> = {
  available: "border-t-green",
  borrowed: "border-t-progress",
  maintenance: "border-t-amber",
  out_of_service: "border-t-racing",
};

function EquipmentCard({ item }: { item: Equipment }) {
  const t = useTranslations("Workshop");
  return (
    <li>
      <Link
        href={`/workshop/${item.id}`}
        className={cn(
          "group flex h-full flex-col gap-3 rounded-lg border border-t-[3px] border-line bg-surface p-4 shadow-card transition-shadow hover:shadow-card-hover sm:p-5",
          STATUS_LINES[item.status],
        )}
      >
        <span className="flex items-start gap-3">
          <CategoryIcon category={item.category} />
          <span className="flex min-w-0 flex-1 flex-wrap items-start justify-between gap-x-3 gap-y-1.5">
            <span className="min-w-0 flex-1 basis-36">
              <bdi className="heading block text-lg leading-tight font-bold tracking-wide break-words text-navy group-hover:text-racing rtl:text-right">
                {item.name}
              </bdi>
              <span className="mt-0.5 block text-xs text-muted">{t(`category.${item.category}`)}</span>
            </span>
            <EquipmentStatusBadge status={item.status} />
          </span>
        </span>
        {item.location ? (
          <span className="flex items-start gap-1.5 text-sm text-muted">
            <MapPin className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <bdi className="min-w-0 break-words rtl:text-right">{item.location}</bdi>
          </span>
        ) : null}
        {/* At the foot of every card, at the same place. */}
        <span className="mt-auto flex flex-wrap gap-1.5 empty:hidden">
          <EquipmentRules item={item} />
        </span>
      </Link>
    </li>
  );
}
