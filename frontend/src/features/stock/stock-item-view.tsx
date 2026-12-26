"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  ArrowUpFromLine,
  ClipboardCheck,
  Lock,
  MapPin,
  Pencil,
  Search,
  ShoppingCart,
  Undo2,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useDeferredValue, useState, type FormEvent, type ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { useMembers } from "@/features/members/use-members";
import { DELIVERABLE_STATUSES, type Deliverable } from "@/features/workflow/api";
import { useDeliverables } from "@/features/workflow/queries";
import { Fact } from "@/features/workflow/summary-card";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { addToStock, changeStockLine, countStock, giveBackToStock, takeFromStock, type StockItemDetail } from "./api";
import { refreshStock, stockKeys, useStockItem, useStockSummary } from "./queries";
import { MovementList, StockGauge, StockLevelBadge } from "./stock-parts";

type Panel = "take" | "giveBack" | "add" | "count" | "edit";

/** A stock line: how many are left, what a manager may record, and its history. */
export function StockItemView() {
  const t = useTranslations("Stock");
  const tErrors = useTranslations("Errors");
  const { id } = useParams<{ id: string }>();
  const item = useStockItem(Number(id));

  if (item.isError) {
    return (
      <PageShell>
        <BackLink href="/stock">{t("title")}</BackLink>
        <Alert tone="error">{errorText(item.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!item.data) {
    return (
      <PageShell>
        <BackLink href="/stock">{t("title")}</BackLink>
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      </PageShell>
    );
  }
  const data = item.data;
  return (
    <PageShell>
      <BackLink href="/stock">{t("title")}</BackLink>
      <Summary item={data} />
      <Card flush title={t("history.title")}>
        {data.movements.length === 0 ? (
          <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("history.empty")}</p>
        ) : (
          <MovementList movements={data.movements} />
        )}
      </Card>
    </PageShell>
  );
}

function Summary({ item }: { item: StockItemDetail }) {
  const t = useTranslations("Stock");
  const tShell = useTranslations("Shell");
  const tPurchasing = useTranslations("Purchasing");
  const summary = useStockSummary();
  const [panel, setPanel] = useState<Panel | null>(null);
  const manage = summary.data?.can_manage ?? false;
  const canTake = summary.data?.can_take ?? false;
  const held = item.held_by_viewer;

  return (
    <section className="space-y-5">
      <PageHeader
        eyebrow={tShell("groups.logistics")}
        title={<bdi className="block break-words rtl:text-right">{item.part.name}</bdi>}
      />
      <div className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
        <div className="grid gap-x-10 gap-y-5 border-b border-line px-4 py-4 sm:px-5 lg:grid-cols-[22rem_minmax(0,1fr)] lg:items-center">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p dir="ltr" className="font-display text-5xl leading-none font-extrabold text-navy tabular-nums">
                {String(item.quantity_available)}
                {item.unit ? (
                  <span className="ms-2 font-sans text-base font-normal text-muted">{item.unit}</span>
                ) : null}
              </p>
              <StockLevelBadge quantity={item.quantity_available} low={item.is_low} />
            </div>
            <StockGauge quantity={item.quantity_available} threshold={item.min_threshold} low={item.is_low} />
            <p className="text-sm text-muted">{t("threshold", { threshold: String(item.min_threshold) })}</p>
          </div>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
            <Fact label={t("panels.location")} className="max-sm:col-span-2">
              <span className="flex items-start gap-1.5">
                <MapPin className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
                <bdi className="min-w-0 break-words rtl:text-right">{item.location || t("noPlace")}</bdi>
              </span>
            </Fact>
            <Fact label={t("category")}>{tPurchasing(`category.${item.part.category}`)}</Fact>
            {item.part.reference ? (
              <Fact label={tPurchasing("details.reference")}>
                <bdi dir="ltr">{item.part.reference}</bdi>
              </Fact>
            ) : null}
          </dl>
        </div>

        <div className="space-y-3 px-4 py-4 sm:px-5">
          {panel === null ? (
            <div className="flex flex-wrap gap-2">
              {canTake ? (
                <Button size="sm" onClick={() => setPanel("take")} disabled={item.quantity_available === 0}>
                  <ArrowUpFromLine className="size-4" aria-hidden="true" />
                  {t("actions.take")}
                </Button>
              ) : null}
              {canTake && held > 0 ? (
                <Button variant="secondary" size="sm" onClick={() => setPanel("giveBack")}>
                  <Undo2 className="size-4 rtl:-scale-x-100" aria-hidden="true" />
                  {t("actions.giveBack")}
                </Button>
              ) : null}
              {manage ? (
                <>
                  <Button variant="secondary" size="sm" onClick={() => setPanel("add")}>
                    <ArrowDownToLine className="size-4" aria-hidden="true" />
                    {t("actions.add")}
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => setPanel("count")}>
                    <ClipboardCheck className="size-4" aria-hidden="true" />
                    {t("actions.count")}
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => setPanel("edit")}>
                    <Pencil className="size-4" aria-hidden="true" />
                    {t("actions.edit")}
                  </Button>
                </>
              ) : null}
              <Link
                href={`/purchasing/requests/new?part=${item.part.id}`}
                className={buttonClassName("secondary", "sm")}
              >
                <ShoppingCart className="size-4" aria-hidden="true" />
                {t("actions.buy")}
              </Link>
            </div>
          ) : (
            <ActionPanel item={item} panel={panel} manage={manage} onClose={() => setPanel(null)} />
          )}
          {held > 0 ? <p className="text-sm font-medium text-ink">{t("heldByYou", { count: String(held) })}</p> : null}
          {summary.data && !manage ? (
            <p className="text-sm text-muted">{canTake ? t("ownName") : t("askManager")}</p>
          ) : null}
        </div>
      </div>
    </section>
  );
}

function ActionPanel({
  item,
  panel,
  manage,
  onClose,
}: {
  item: StockItemDetail;
  panel: Panel;
  manage: boolean;
  onClose: () => void;
}) {
  const t = useTranslations("Stock");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const act = useMutation({
    mutationFn: (run: () => Promise<StockItemDetail>) => run(),
    onSuccess: async (saved) => {
      queryClient.setQueryData(stockKeys.line(saved.id), saved);
      onClose();
      await refreshStock(queryClient);
    },
  });
  const error = act.isError ? <Alert tone="error">{errorText(act.error, tErrors)}</Alert> : null;
  const props = { item, pending: act.isPending, error, onClose };

  switch (panel) {
    case "take":
      return (
        <TakeForm {...props} manage={manage} onSubmit={(body) => act.mutate(() => takeFromStock(item.id, body))} />
      );
    case "giveBack":
      return (
        <QuantityForm
          {...props}
          title={t("panels.giveBackTitle")}
          quantityLabel={t("panels.giveBackQuantity", { held: String(item.held_by_viewer) })}
          notesLabel={t("panels.notes")}
          confirm={t("panels.giveBackConfirm")}
          max={item.held_by_viewer}
          notesOptional
          onSubmit={(quantity, notes) => act.mutate(() => giveBackToStock(item.id, { quantity, notes }))}
        />
      );
    case "add":
      return (
        <QuantityForm
          {...props}
          title={t("panels.addTitle")}
          quantityLabel={t("panels.quantity")}
          notesLabel={t("panels.addNotes")}
          confirm={t("panels.addConfirm")}
          onSubmit={(quantity, notes) => act.mutate(() => addToStock(item.id, { quantity, notes }))}
        />
      );
    case "count":
      return (
        <QuantityForm
          {...props}
          title={t("panels.countTitle")}
          quantityLabel={t("panels.counted")}
          notesLabel={t("panels.countNotes")}
          confirm={t("panels.countConfirm")}
          allowZero
          difference
          onSubmit={(counted, notes) => act.mutate(() => countStock(item.id, { counted, notes }))}
        />
      );
    case "edit":
      return (
        <EditForm
          {...props}
          onSubmit={(location, threshold, unit) =>
            act.mutate(() =>
              changeStockLine(item.id, {
                location,
                min_threshold: threshold,
                ...(unit !== item.unit ? { unit } : {}),
              }),
            )
          }
        />
      );
  }
}

type FormProps = { item: StockItemDetail; pending: boolean; error: ReactNode; onClose: () => void };

function PanelFrame({
  title,
  children,
  onSubmit,
}: {
  title: string;
  children: ReactNode;
  onSubmit: (event: FormEvent) => void;
}) {
  return (
    <form onSubmit={onSubmit} className="space-y-4 rounded-md border border-line bg-canvas p-4" noValidate>
      <h2 className="text-base font-bold text-navy">{title}</h2>
      {children}
    </form>
  );
}

function PanelButtons({
  confirm,
  pending,
  disabled = false,
  onClose,
}: {
  confirm: string;
  pending: boolean;
  disabled?: boolean;
  onClose: () => void;
}) {
  const t = useTranslations("Stock");
  return (
    <div className="flex flex-wrap gap-2">
      <Button type="submit" size="sm" loading={pending} disabled={disabled}>
        {confirm}
      </Button>
      <Button variant="ghost" size="sm" onClick={onClose}>
        {t("panels.back")}
      </Button>
    </div>
  );
}

/** Who receives the parts: any member, chosen by a stock manager. */
function HandedToSelect({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const t = useTranslations("Stock");
  const members = useMembers();
  return (
    <SelectField label={t("panels.handedTo")} value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{t("panels.nobody")}</option>
      {members.data
        ?.filter((member) => member.status !== "alumni")
        .map((member) => (
          <option key={member.id} value={member.id}>
            {member.first_name} {member.last_name}
          </option>
        ))}
    </SelectField>
  );
}

/** Who receives the parts for everyone else: themselves, which they cannot change (the API refuses it too). */
function HandedToMe() {
  const t = useTranslations("Stock");
  const me = useMe();
  return (
    <TextField
      label={t("panels.handedTo")}
      icon={<Lock />}
      readOnly
      value={me.data ? `${me.data.first_name} ${me.data.last_name}` : ""}
      className="cursor-default bg-canvas"
    />
  );
}

/** An exit: how many, for which deliverable, and to whom (themselves, unless they manage the stock). */
function TakeForm({
  item,
  manage,
  pending,
  error,
  onClose,
  onSubmit,
}: FormProps & { manage: boolean; onSubmit: (body: Parameters<typeof takeFromStock>[1]) => void }) {
  const t = useTranslations("Stock");
  const [quantity, setQuantity] = useState("1");
  const [deliverable, setDeliverable] = useState<Deliverable | null>(null);
  const [handedTo, setHandedTo] = useState("");
  const [notes, setNotes] = useState("");
  const count = Number(quantity);
  const valid = Number.isInteger(count) && count >= 1 && count <= item.quantity_available;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) {
      onSubmit({
        quantity: count,
        deliverable_id: deliverable?.id ?? null,
        // Anyone but a manager takes the parts themselves: the API writes their name.
        ...(manage ? { handed_to_id: handedTo ? Number(handedTo) : null } : {}),
        notes: notes.trim(),
      });
    }
  }

  return (
    <PanelFrame title={t("panels.takeTitle")} onSubmit={submit}>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("panels.quantityOf", { available: String(item.quantity_available) })}
          type="number"
          min={1}
          max={item.quantity_available}
          step={1}
          inputMode="numeric"
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
          autoFocus
        />
        {manage ? <HandedToSelect value={handedTo} onChange={setHandedTo} /> : <HandedToMe />}
      </div>
      <DeliverablePicker deliverable={deliverable} onChange={setDeliverable} />
      <TextArea
        label={t("panels.notes")}
        rows={2}
        dir="auto"
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
      />
      {!valid && quantity !== "" ? (
        <p className="text-sm text-racing-strong">
          {t("panels.tooMany", { available: String(item.quantity_available) })}
        </p>
      ) : null}
      {error}
      <PanelButtons confirm={t("panels.takeConfirm")} pending={pending} disabled={!valid} onClose={onClose} />
    </PanelFrame>
  );
}

/** The parts may still be recorded once the work is validated, never for a cancelled deliverable. */
const TAKEN_FOR = DELIVERABLE_STATUSES.filter((status) => status !== "cancelled").join(",");

const deliverableName = (item: Deliverable) => [item.code, item.title].filter(Boolean).join(" · ");

/** The deliverable the parts are taken for: searched by its code or title. */
function DeliverablePicker({
  deliverable,
  onChange,
}: {
  deliverable: Deliverable | null;
  onChange: (deliverable: Deliverable | null) => void;
}) {
  const t = useTranslations("Stock");
  const tErrors = useTranslations("Errors");
  const [search, setSearch] = useState("");
  const words = useDeferredValue(search).trim();
  const found = useDeliverables({ search: words, status: TAKEN_FOR }, words.length >= 2);
  if (deliverable) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-surface px-4 py-3 text-sm">
        <p className="min-w-0">
          {t("panels.forDeliverable")} <bdi className="font-medium text-ink">{deliverableName(deliverable)}</bdi>
          <span className="text-muted">
            {" "}
            · <bdi>{deliverable.work_order.title}</bdi>
          </span>
        </p>
        <Button variant="ghost" size="sm" onClick={() => onChange(null)}>
          {t("panels.otherDeliverable")}
        </Button>
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <TextField
        label={t("panels.deliverable")}
        type="search"
        icon={<Search />}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        placeholder={t("panels.deliverablePlaceholder")}
      />
      {words.length < 2 ? null : found.isError ? (
        <Alert tone="error">{errorText(found.error, tErrors)}</Alert>
      ) : !found.data ? null : found.data.length === 0 ? (
        <p className="text-sm text-muted">{t("panels.noDeliverable")}</p>
      ) : (
        <ul className="divide-y divide-line overflow-hidden rounded-md border border-line bg-surface">
          {found.data.slice(0, 6).map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => onChange(item)}
                className="flex w-full flex-col items-start px-4 py-2 text-start text-sm hover:bg-canvas"
              >
                <bdi className="font-medium text-ink">{deliverableName(item)}</bdi>
                <bdi className="text-xs text-muted">{item.work_order.title}</bdi>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

type QuantityFormProps = FormProps & {
  title: string;
  quantityLabel: string;
  notesLabel: string;
  confirm: string;
  /** A count may be 0 (nothing left); an entry is at least 1. */
  allowZero?: boolean;
  /** Shows the difference with the stock (a count). */
  difference?: boolean;
  /** No more than this (parts put back). */
  max?: number;
  notesOptional?: boolean;
  onSubmit: (quantity: number, notes: string) => void;
};

/** A manual entry, a count or a return: a number and why (required, except for a return). */
function QuantityForm({
  item,
  pending,
  error,
  onClose,
  title,
  quantityLabel,
  notesLabel,
  confirm,
  allowZero = false,
  difference = false,
  max,
  notesOptional = false,
  onSubmit,
}: QuantityFormProps) {
  const t = useTranslations("Stock");
  const [quantity, setQuantity] = useState("");
  const [notes, setNotes] = useState("");
  const count = Number(quantity);
  const tooMany = max !== undefined && count > max;
  const valid =
    quantity !== "" &&
    Number.isInteger(count) &&
    count >= (allowZero ? 0 : 1) &&
    !tooMany &&
    (notesOptional || notes.trim().length > 0);
  const gap = count - item.quantity_available;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) {
      onSubmit(count, notes.trim());
    }
  }

  return (
    <PanelFrame title={title} onSubmit={submit}>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={quantityLabel}
          type="number"
          min={allowZero ? 0 : 1}
          max={max}
          step={1}
          inputMode="numeric"
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
          autoFocus
        />
        {difference && quantity !== "" && Number.isInteger(count) ? (
          <p className="self-end pb-3 text-sm text-ink" aria-live="polite">
            {gap === 0
              ? t("panels.noDifference")
              : t("panels.difference", { difference: gap > 0 ? `+${gap}` : String(gap) })}
          </p>
        ) : null}
      </div>
      <TextArea
        label={notesLabel}
        rows={2}
        dir="auto"
        required={!notesOptional}
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
      />
      {tooMany ? <p className="text-sm text-racing-strong">{t("panels.tooMany", { available: String(max) })}</p> : null}
      {error}
      <PanelButtons confirm={confirm} pending={pending} disabled={!valid} onClose={onClose} />
    </PanelFrame>
  );
}

function EditForm({
  item,
  pending,
  error,
  onClose,
  onSubmit,
}: FormProps & { onSubmit: (location: string, threshold: number, unit: string) => void }) {
  const t = useTranslations("Stock");
  const [location, setLocation] = useState(item.location);
  const [threshold, setThreshold] = useState(String(item.min_threshold));
  const [unit, setUnit] = useState(item.unit ?? "pcs");
  const count = Number(threshold);
  const valid = threshold !== "" && Number.isInteger(count) && count >= 0;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) {
      onSubmit(location.trim(), count, unit.trim() || "pcs");
    }
  }

  return (
    <PanelFrame title={t("panels.editTitle")} onSubmit={submit}>
      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label={t("panels.location")}
          value={location}
          onChange={(event) => setLocation(event.target.value)}
          autoFocus
        />
        <TextField
          label={t("panels.threshold")}
          type="number"
          min={0}
          step={1}
          inputMode="numeric"
          value={threshold}
          onChange={(event) => setThreshold(event.target.value)}
        />
        <TextField
          label={t("panels.unit")}
          maxLength={50}
          value={unit}
          onChange={(event) => setUnit(event.target.value)}
        />
      </div>
      {error}
      <PanelButtons confirm={t("panels.editConfirm")} pending={pending} disabled={!valid} onClose={onClose} />
    </PanelFrame>
  );
}
