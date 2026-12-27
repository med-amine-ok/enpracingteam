"use client";

import { useMutation } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, FileSpreadsheet, Handshake, Plus, Search } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { LoadError } from "@/components/ui/load-error";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { StatStrip } from "@/components/ui/stat-strip";
import { TextField } from "@/components/ui/text-field";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { FinanceTabs, yearsAround } from "../finance-parts";
import { useFinanceSummary } from "../queries";
import {
  exportSponsors,
  PAGE_SIZE,
  SPONSOR_STATUSES,
  SPONSOR_TYPES,
  type SponsorFilters,
  type SponsorOrdering,
  type SponsorshipSummary,
} from "./api";
import { useSponsors, useSponsorSummary } from "./queries";
import { SponsorForm } from "./sponsor-form";
import { SponsorPacks } from "./sponsor-packs";
import { Amounts } from "./sponsor-parts";
import { SponsorTotals } from "./sponsor-totals";
import { SponsorsTable } from "./sponsors-table";

/** What was chosen above the table. Kept while the page of a sponsor is read, so that coming back finds it again. */
type View = { filters: SponsorFilters; ordering: SponsorOrdering; page: number };
const START: View = { filters: {}, ordering: "sponsor_name", page: 1 };
const KEPT = "sponsors-view";

function keptView(): View {
  try {
    return { ...START, ...(JSON.parse(sessionStorage.getItem(KEPT) ?? "{}") as Partial<View>) };
  } catch {
    return START;
  }
}

/** The sponsors: one per line, to search, filter, sort and export, with the totals of what is shown. */
export function SponsorsPage() {
  const t = useTranslations("Sponsors");
  const summary = useFinanceSummary();
  const tErrors = useTranslations("Errors");
  const tShell = useTranslations("Shell");
  const [adding, setAdding] = useState(false);
  const canSee = summary.data?.can_see_sponsors ?? false;
  const manage = summary.data?.can_manage_sponsors ?? false;

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("intro")}>
        {manage && !adding ? (
          <Button onClick={() => setAdding(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("new")}
          </Button>
        ) : null}
      </PageHeader>
      <FinanceTabs current="sponsors" summary={summary.data} />
      {summary.isError ? (
        <Alert tone="error">{errorText(summary.error, tErrors)}</Alert>
      ) : !summary.data ? (
        <TablePlaceholder />
      ) : !canSee ? (
        <Alert tone="info">{t("noAccess")}</Alert>
      ) : (
        <>
          {adding ? <SponsorForm onClose={() => setAdding(false)} /> : null}
          <SponsorList manage={manage} year={summary.data.fiscal_year} onAdd={() => setAdding(true)} />
          {manage ? <SponsorPacks /> : null}
        </>
      )}
    </PageShell>
  );
}

function TablePlaceholder() {
  return (
    <div className="space-y-2" aria-hidden="true">
      {Array.from({ length: 6 }, (_, index) => (
        <div key={index} className="h-14 animate-pulse rounded-lg border border-line bg-surface" />
      ))}
    </div>
  );
}

function SponsorList({ manage, year, onAdd }: { manage: boolean; year: string; onAdd: () => void }) {
  const t = useTranslations("Sponsors");
  const tErrors = useTranslations("Errors");
  const locale = useLocale();
  // Only rendered once the viewer's rights are known, so in the browser.
  const [view, setView] = useState<View>(keptView);
  const [text, setText] = useState(view.filters.search ?? "");
  const { filters, ordering, page } = view;

  // The search leaves when the typing stops.
  useEffect(() => {
    const search = text.trim();
    if (search === (filters.search ?? "")) {
      return;
    }
    const timer = setTimeout(() => change({ search: search || undefined }), 300);
    return () => clearTimeout(timer);
  });

  function show(next: View) {
    setView(next);
    sessionStorage.setItem(KEPT, JSON.stringify(next));
  }
  function change(changes: Partial<SponsorFilters>) {
    show({ ...view, filters: { ...filters, ...changes }, page: 1 });
  }

  const sponsors = useSponsors({ ...filters, ordering, page });
  const summary = useSponsorSummary(filters);
  // The totals name every pack; the one of a kept search may have been removed since.
  const packs = summary.data?.by_pack.flatMap((row) => row.pack ?? []) ?? [];
  if (filters.pack && filters.pack !== "none" && !packs.includes(filters.pack)) {
    packs.push(filters.pack);
  }
  const count = sponsors.data?.count ?? 0;
  const pages = Math.max(1, Math.ceil(count / PAGE_SIZE));
  const active = [filters.status, filters.type, filters.pack, filters.attention, filters.year].filter(Boolean).length;
  const filtered = active > 0 || Boolean(filters.search);
  const save = useMutation({
    mutationFn: () =>
      exportSponsors({ ...filters, ordering }, locale as "fr", `sponsors-${clubToday(new Date())}.xlsx`),
  });
  // The last line of a page was removed, or the filters kept are older than the list.
  const beyond = sponsors.data && !sponsors.isPlaceholderData && page > pages;

  useEffect(() => {
    if (beyond) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- the server says how many pages there are
      setView((now) => ({ ...now, page: pages }));
    }
  }, [beyond, pages]);

  return (
    <section className="space-y-4" aria-label={t("title")}>
      {summary.data && manage ? <Overview summary={summary.data} /> : null}

      <FilterBar
        label={t("filters.label")}
        active={active}
        search={
          <TextField
            label={t("filters.search")}
            type="search"
            icon={<Search />}
            placeholder={t("filters.searchPlaceholder")}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        }
      >
        <SelectField
          label={t("table.status")}
          value={filters.status ?? ""}
          onChange={(event) => change({ status: event.target.value || undefined })}
        >
          <option value="">{t("filters.allStatuses")}</option>
          {SPONSOR_STATUSES.map((status) => (
            <option key={status} value={status}>
              {t(`status.${status}`)}
            </option>
          ))}
          {/* Not chosen any more: only to find the ones saved before. */}
          {summary.data?.by_status.declined || filters.status === "declined" ? (
            <option value="declined">{t("status.declined")}</option>
          ) : null}
        </SelectField>
        <SelectField
          label={t("table.type")}
          value={filters.type ?? ""}
          onChange={(event) => change({ type: (event.target.value || undefined) as SponsorFilters["type"] })}
        >
          <option value="">{t("filters.allTypes")}</option>
          {SPONSOR_TYPES.map((type) => (
            <option key={type} value={type}>
              {t(`type.${type}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("table.pack")}
          value={filters.pack ?? ""}
          onChange={(event) => change({ pack: event.target.value || undefined })}
        >
          <option value="">{t("filters.allPacks")}</option>
          {packs.map((pack) => (
            <option key={pack} value={pack}>
              {pack}
            </option>
          ))}
          <option value="none">{t("totals.noPack")}</option>
        </SelectField>
        <SelectField
          label={t("filters.attention")}
          value={filters.attention ?? ""}
          onChange={(event) => change({ attention: (event.target.value || undefined) as SponsorFilters["attention"] })}
        >
          <option value="">{t("filters.allAttention")}</option>
          <option value="follow_up">{t("followUpDue")}</option>
          <option value="expiring">{t("endsSoon")}</option>
        </SelectField>
        <SelectField
          label={t("filters.year")}
          value={filters.year ?? ""}
          onChange={(event) => change({ year: event.target.value || undefined })}
        >
          <option value="">{t("filters.allYears")}</option>
          {yearsAround(year)
            .slice(1)
            .map((one) => (
              <option key={one} value={one}>
                {one}
              </option>
            ))}
        </SelectField>
      </FilterBar>

      {sponsors.isError ? (
        <LoadError error={sponsors.error} />
      ) : !sponsors.data ? (
        <TablePlaceholder />
      ) : count === 0 ? (
        <EmptyState
          icon={<Handshake />}
          title={filtered ? t("emptyFiltered") : t("empty")}
          text={!filtered && manage ? t("emptyText") : undefined}
          action={
            filtered ? (
              <Button
                variant="secondary"
                onClick={() => {
                  setText("");
                  show({ ...START, ordering });
                }}
              >
                {t("filters.clear")}
              </Button>
            ) : manage ? (
              <Button onClick={onAdd}>{t("new")}</Button>
            ) : undefined
          }
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted" aria-live="polite">
              {t("shown", {
                first: String((page - 1) * PAGE_SIZE + 1),
                last: String(Math.min(page * PAGE_SIZE, count)),
                count,
              })}
            </p>
            {manage ? (
              <Button variant="secondary" size="sm" onClick={() => save.mutate()} loading={save.isPending}>
                <FileSpreadsheet className="size-4" aria-hidden="true" />
                {t("export")}
              </Button>
            ) : null}
          </div>
          {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
          <SponsorsTable
            sponsors={sponsors.data.results}
            ordering={ordering}
            onSort={(next) => show({ ...view, ordering: next, page: 1 })}
            withAmounts={manage}
            busy={sponsors.isPlaceholderData}
          />
          {pages > 1 ? (
            <nav aria-label={t("pages.label")} className="flex items-center justify-center gap-3">
              <Button
                variant="secondary"
                size="sm"
                disabled={page <= 1}
                onClick={() => show({ ...view, page: page - 1 })}
              >
                <ChevronLeft className="size-4 rtl:rotate-180" aria-hidden="true" />
                {t("pages.previous")}
              </Button>
              <span className="text-sm text-muted tabular-nums">
                {t("pages.where", { page: String(page), pages: String(pages) })}
              </span>
              <Button
                variant="secondary"
                size="sm"
                disabled={page >= pages}
                onClick={() => show({ ...view, page: page + 1 })}
              >
                {t("pages.next")}
                <ChevronRight className="size-4 rtl:rotate-180" aria-hidden="true" />
              </Button>
            </nav>
          ) : null}
          {summary.data && manage ? <SponsorTotals summary={summary.data} /> : null}
        </>
      )}
    </section>
  );
}

/** What was agreed, what was received, what is still discussed: of the sponsors shown. */
function Overview({ summary }: { summary: SponsorshipSummary }) {
  const t = useTranslations("Sponsors");
  // Several currencies are written one under the other: smaller, so that they hold.
  const size = summary.amounts.length > 1 ? "block text-xl leading-tight" : "block text-2xl leading-tight";
  return (
    <StatStrip
      label={t("totals.label")}
      stats={[
        {
          key: "count",
          label: t("title"),
          value: <span className={size}>{summary.count}</span>,
          hint: t("totals.agreedCount", { count: summary.agreed_count }),
        },
        ...(["agreed", "in_hand", "expected"] as const).map((of) => ({
          key: of,
          label: t(of === "in_hand" ? "totals.inHand" : `totals.${of}`),
          value: (
            <span className={size}>
              <Amounts amounts={summary.amounts} of={of} />
            </span>
          ),
          hint: t(of === "in_hand" ? "totals.inHandHint" : `totals.${of}Hint`),
        })),
      ]}
    />
  );
}
