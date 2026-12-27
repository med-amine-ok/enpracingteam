"use client";

import { ChevronRight, Layers, PackageSearch, Search } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { Fragment, useDeferredValue, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { TextField } from "@/components/ui/text-field";
import { normalizeText } from "@/features/members/search";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import type { PurchaseFilters, PurchaseRequest, PurchaseSummary } from "./api";
import { PurchasePriorityBadge, useMoney } from "./badges";
import { OrderTogetherForm } from "./grouped-orders";
import { PurchaseProgress } from "./purchase-steps";
import { NewPurchaseLink, PurchasingTabs } from "./purchasing-tabs";
import { usePurchases, usePurchaseSummary } from "./queries";

type View = "open" | "to_approve" | "mine" | "to_order" | "delivered" | "cancelled" | "all";

const FILTERS: Record<View, PurchaseFilters> = {
  open: { open: true },
  to_approve: { to_approve: true },
  mine: { mine: true },
  to_order: { status: "a_commander" },
  delivered: { status: "livre" },
  cancelled: { status: "annule" },
  all: {},
};

/** How many requests each view shows, from the counters (undefined: no number to show). */
function viewCounts(summary: PurchaseSummary | undefined): Partial<Record<View, number>> {
  if (!summary) {
    return {};
  }
  const steps = summary.by_status;
  return {
    open: steps.a_valider_chef + steps.a_valider_operations + steps.a_commander + steps.en_commande,
    to_approve: summary.to_approve,
    mine: summary.mine,
    to_order: steps.a_commander,
  };
}

/** Every word of the search appears in the part (name, reference) or the requester's name. */
function matches(purchase: PurchaseRequest, words: string[]) {
  const text = normalizeText(
    [
      purchase.part.name,
      purchase.part.reference,
      `${purchase.requested_by.first_name} ${purchase.requested_by.last_name}`,
      purchase.subsystem?.name ?? "",
      purchase.org_unit?.name ?? "",
    ].join(" "),
  );
  return words.every((word) => text.includes(word));
}

/** The purchase requests of the club: what awaits whom, the viewer's own, the history. */
export function PurchasesPage() {
  const t = useTranslations("Purchasing");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const summary = usePurchaseSummary();
  const [view, setView] = useState<View>("open");
  const [query, setQuery] = useState("");
  // Operations tick requests to order, then order them together (decision D-023).
  const [chosen, setChosen] = useState<number[]>([]);
  const [ordering, setOrdering] = useState(false);
  const [ordered, setOrdered] = useState(0);
  const purchases = usePurchases(FILTERS[view]);
  const words = normalizeText(useDeferredValue(query)).split(/\s+/).filter(Boolean);
  const shown = purchases.data?.filter((purchase) => matches(purchase, words));
  const counts = viewCounts(summary.data);
  const choosing = view === "to_order" && !!summary.data?.can_manage;
  const selectable = choosing && !ordering;
  const together = purchases.data?.filter((purchase) => chosen.includes(purchase.id)) ?? [];

  function show(value: View) {
    setView(value);
    setChosen([]);
    setOrdering(false);
    setOrdered(0);
  }

  function toggle(id: number) {
    setOrdered(0);
    setChosen((current) => (current.includes(id) ? current.filter((other) => other !== id) : [...current, id]));
  }
  // "To approve by me" only for those who have some; "To order" only for Operations.
  const views: View[] = [
    "open",
    ...(counts.to_approve ? (["to_approve"] as const) : []),
    "mine",
    ...(summary.data?.can_manage ? (["to_order"] as const) : []),
    "delivered",
    "cancelled",
    "all",
  ];

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("intro")}>
        <NewPurchaseLink />
      </PageHeader>
      <PurchasingTabs current="requests" />

      <div className="flex flex-wrap items-end gap-3">
        <Segmented
          label={t("viewLabel")}
          value={view}
          onChange={show}
          options={views.map((value) => ({
            value,
            label: t(`views.${value}`),
            count: counts[value],
            attention: value === "to_approve",
          }))}
        />
        <div className="min-w-0 flex-1 basis-60">
          <TextField
            label={t("searchLabel")}
            type="search"
            icon={<Search />}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("searchPlaceholder")}
          />
        </div>
      </div>

      {ordered > 0 ? <Alert tone="success">{t("batch.done", { count: ordered })}</Alert> : null}
      {choosing && ordering ? (
        <OrderTogetherForm
          purchases={together}
          onDone={(count) => {
            setOrdering(false);
            setChosen([]);
            setOrdered(count);
          }}
          onClose={() => setOrdering(false)}
        />
      ) : choosing && (shown?.length ?? 0) > 1 ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface px-4 py-3 shadow-card sm:px-5">
          <p className="text-sm text-muted" aria-live="polite">
            {chosen.length < 2 ? t("batch.hint") : t("batch.selected", { count: chosen.length })}
          </p>
          <Button size="sm" disabled={together.length < 2} onClick={() => setOrdering(true)}>
            <Layers className="size-4" aria-hidden="true" />
            {t("actions.orderTogether", { count: together.length })}
          </Button>
        </div>
      ) : null}

      {purchases.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(purchases.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => purchases.refetch()}>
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
        <EmptyState icon={<PackageSearch />} title={words.length ? t("noMatch") : t(`empty.${view}`)} />
      ) : (
        <section
          aria-label={t(`views.${view}`)}
          className="@container overflow-hidden rounded-lg border border-line bg-surface shadow-card"
        >
          <div
            aria-hidden="true"
            className={cn(
              "hidden border-b border-line bg-canvas px-5 py-3 text-xs font-semibold text-muted @4xl:grid",
              columnsOf(selectable),
            )}
          >
            <span>{t("columns.priority")}</span>
            <span>{t("columns.part")}</span>
            <span>{t("columns.for")}</span>
            <span>{t("columns.requester")}</span>
            <span>{t("columns.status")}</span>
            <span />
          </div>
          <ul className="divide-y divide-line">
            {shown.map((purchase) => (
              <PurchaseRow
                key={purchase.id}
                purchase={purchase}
                choice={
                  selectable
                    ? { checked: chosen.includes(purchase.id), onChange: () => toggle(purchase.id) }
                    : undefined
                }
              />
            ))}
          </ul>
        </section>
      )}
    </PageShell>
  );
}

/** The columns of the list, from the place of a large screen; wider at the start for the box to tick. */
function columnsOf(selectable: boolean) {
  return cn(
    "@4xl:items-center @4xl:gap-x-5",
    selectable
      ? "@4xl:grid-cols-[5.75rem_minmax(0,2.1fr)_minmax(0,1.7fr)_minmax(0,1fr)_minmax(0,1.4fr)_1rem]"
      : "@4xl:grid-cols-[4.25rem_minmax(0,2.1fr)_minmax(0,1.7fr)_minmax(0,1fr)_minmax(0,1.4fr)_1rem]",
  );
}

/** Project · subsystem, or the unit: what the part is for. */
export function PurchaseTarget({
  purchase,
}: {
  purchase: Pick<PurchaseRequest, "project" | "subsystem" | "org_unit">;
}) {
  const names = purchase.subsystem ? [purchase.project?.name, purchase.subsystem.name] : [purchase.org_unit?.name];
  return (
    <>
      {names
        .filter((name): name is string => !!name)
        .map((name, index) => (
          <span key={index}>
            {index > 0 ? " · " : null}
            <bdi>{name}</bdi>
          </span>
        ))}
    </>
  );
}

type Choice = { checked: boolean; onChange: () => void };

function PurchaseRow({ purchase, choice }: { purchase: PurchaseRequest; choice?: Choice }) {
  const t = useTranslations("Purchasing");
  const format = useFormatter();
  const money = useMoney();
  const requester = `${purchase.requested_by.first_name} ${purchase.requested_by.last_name}`;
  const details = [
    purchase.part.reference ? <bdi key="reference">{purchase.part.reference}</bdi> : null,
    purchase.requested_date ? (
      <span key="date">
        {t("neededBy", {
          date: format.dateTime(new Date(purchase.requested_date), { dateStyle: "medium", numberingSystem: "latn" }),
        })}
      </span>
    ) : null,
  ].filter(Boolean);
  return (
    <li
      className={cn(
        "relative grid gap-x-3 gap-y-1 px-4 py-3.5 transition-colors hover:bg-canvas sm:px-5 @4xl:py-3",
        choice
          ? "grid-cols-[4.75rem_minmax(0,1fr)] @xl:grid-cols-[4.75rem_minmax(0,1fr)_12rem]"
          : "grid-cols-[3rem_minmax(0,1fr)] @xl:grid-cols-[3rem_minmax(0,1fr)_12rem]",
        columnsOf(!!choice),
      )}
    >
      <div className="flex items-center gap-3 self-start @4xl:self-center">
        {choice ? (
          // Above the link that covers the row.
          <input
            type="checkbox"
            checked={choice.checked}
            onChange={choice.onChange}
            aria-label={t("batch.select", { part: purchase.part.name })}
            className="relative z-10 size-4.5 cursor-pointer accent-navy"
          />
        ) : null}
        <PurchasePriorityBadge priority={purchase.priority} />
      </div>
      <div className="min-w-0">
        <p className="leading-snug break-words">
          {/* The whole row opens the request (the link covers it). */}
          <Link
            href={`/purchasing/requests/${purchase.id}`}
            className="text-sm font-semibold text-navy after:absolute after:inset-0 hover:text-racing"
          >
            <bdi>{purchase.part.name}</bdi>
          </Link>{" "}
          <span className="text-sm whitespace-nowrap text-muted">
            {t("times", { quantity: String(purchase.quantity) })}
          </span>
        </p>
        {details.length > 0 ? (
          <p className="mt-0.5 text-xs break-words text-muted">
            {details.map((detail, index) => (
              <Fragment key={index}>
                {index > 0 ? " · " : null}
                {detail}
              </Fragment>
            ))}
          </p>
        ) : null}
      </div>
      <p className="col-start-2 min-w-0 text-sm break-words text-ink @4xl:col-start-auto">
        <PurchaseTarget purchase={purchase} />
      </p>
      <p className="col-start-2 min-w-0 text-sm break-words text-muted @4xl:col-start-auto @4xl:text-ink">
        <bdi>{requester}</bdi>
      </p>
      {/* Under the rest on a phone, beside it from a larger place, in its own column on a large screen. */}
      <div className="col-start-2 mt-1 min-w-0 space-y-1.5 @xl:col-start-3 @xl:row-span-3 @xl:row-start-1 @xl:mt-0 @4xl:col-start-auto @4xl:row-span-1 @4xl:row-start-auto">
        <PurchaseProgress status={purchase.status} />
        {purchase.order ? (
          <p className="text-xs break-words text-muted">
            <bdi>{purchase.order.supplier.name}</bdi>
            {purchase.order.total_price_dzd ? ` · ${money(purchase.order.total_price_dzd)}` : null}
          </p>
        ) : null}
      </div>
      <ChevronRight className="hidden size-4 text-subtle @4xl:block rtl:rotate-180" aria-hidden="true" />
    </li>
  );
}
