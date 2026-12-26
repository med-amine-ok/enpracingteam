"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Mail, MapPin, Pencil, Phone, Plus, Search, Truck, UserRound } from "lucide-react";
import { useTranslations } from "next-intl";
import { Fragment, useDeferredValue, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { normalizeText } from "@/features/members/search";
import { useMembers } from "@/features/members/use-members";
import { errorText } from "@/lib/error-text";
import {
  SUPPLIER_STATUSES,
  SUPPLIER_TYPES,
  createSupplier,
  updateSupplier,
  type Supplier,
  type SupplierStatus,
  type SupplierType,
  type SupplierWrite,
} from "./api";
import { SupplierStatusBadge, SupplierTypeBadge } from "./badges";
import { PurchasingTabs } from "./purchasing-tabs";
import { refreshPurchasing, usePurchaseSummary, useSuppliers } from "./queries";

function supplierMatches(supplier: Supplier, words: string[]) {
  const text = normalizeText(
    [supplier.name, supplier.technical_capabilities, supplier.city, supplier.country].join(" "),
  );
  return words.every((word) => text.includes(word));
}

/** The club's suppliers and subcontractors: what they can do, where, how far the request went. */
export function SuppliersPage() {
  const t = useTranslations("Purchasing");
  const tShell = useTranslations("Shell");
  const tWorkflow = useTranslations("Workflow");
  const tErrors = useTranslations("Errors");
  const suppliers = useSuppliers();
  const summary = usePurchaseSummary();
  const [query, setQuery] = useState("");
  const [type, setType] = useState<SupplierType | "">("");
  const [status, setStatus] = useState<SupplierStatus | "">("");
  const [adding, setAdding] = useState(false);
  const words = normalizeText(useDeferredValue(query)).split(/\s+/).filter(Boolean);
  const shown = suppliers.data?.filter(
    (supplier) =>
      supplierMatches(supplier, words) && (!type || supplier.type === type) && (!status || supplier.status === status),
  );

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("title")} description={t("suppliers.intro")}>
        {summary.data?.can_manage && !adding ? (
          <Button onClick={() => setAdding(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("suppliers.add")}
          </Button>
        ) : null}
      </PageHeader>
      <PurchasingTabs current="suppliers" />

      {adding ? (
        <Card title={t("suppliers.addTitle")}>
          <SupplierForm onDone={() => setAdding(false)} />
        </Card>
      ) : null}

      <FilterBar
        label={tWorkflow("filters")}
        active={Number(!!type) + Number(!!status)}
        search={
          <TextField
            label={t("suppliers.search")}
            type="search"
            icon={<Search />}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("suppliers.searchPlaceholder")}
          />
        }
      >
        <SelectField
          label={t("suppliers.type")}
          value={type}
          onChange={(event) => setType(event.target.value as SupplierType | "")}
        >
          <option value="">{t("suppliers.allTypes")}</option>
          {SUPPLIER_TYPES.map((value) => (
            <option key={value} value={value}>
              {t(`supplierType.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("suppliers.status")}
          value={status}
          onChange={(event) => setStatus(event.target.value as SupplierStatus | "")}
        >
          <option value="">{t("suppliers.allStatuses")}</option>
          {SUPPLIER_STATUSES.map((value) => (
            <option key={value} value={value}>
              {t(`supplierStatus.${value}`)}
            </option>
          ))}
        </SelectField>
      </FilterBar>

      {suppliers.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(suppliers.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => suppliers.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !shown ? (
        <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
          {Array.from({ length: 4 }, (_, index) => (
            <li key={index} className="h-48 animate-pulse rounded-lg border border-line bg-surface" />
          ))}
        </ul>
      ) : shown.length === 0 ? (
        <EmptyState icon={<Truck />} title={suppliers.data?.length ? t("suppliers.noMatch") : t("suppliers.empty")} />
      ) : (
        <>
          <p className="text-sm text-muted" aria-live="polite">
            {t("suppliers.count", { count: shown.length, shown: String(shown.length) })}
          </p>
          <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {shown.map((supplier) => (
              <SupplierCard key={supplier.id} supplier={supplier} />
            ))}
          </ul>
        </>
      )}
    </PageShell>
  );
}

function SupplierCard({ supplier }: { supplier: Supplier }) {
  const t = useTranslations("Purchasing");
  const [editing, setEditing] = useState(false);
  if (editing) {
    return (
      <li className="md:col-span-full">
        <Card title={t("suppliers.editTitle", { name: supplier.name })}>
          <SupplierForm supplier={supplier} onDone={() => setEditing(false)} />
        </Card>
      </li>
    );
  }
  const place = [supplier.city, supplier.country].filter(Boolean).join(", ");
  const contact = [supplier.contact_name, supplier.contact_role].filter(Boolean).join(" — ");
  return (
    <li className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-2">
          <h2
            dir="auto"
            className="font-display text-lg leading-snug font-bold tracking-wide break-words text-navy uppercase rtl:text-right"
          >
            {supplier.name}
          </h2>
          <div className="flex flex-wrap gap-1.5">
            <SupplierStatusBadge status={supplier.status} />
            <SupplierTypeBadge type={supplier.type} />
            {supplier.partner_since ? (
              <Badge tone="neutral">{t("suppliers.partnerSince", { year: String(supplier.partner_since) })}</Badge>
            ) : null}
          </div>
        </div>
        {supplier.can_edit ? (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setEditing(true)}
            aria-label={t("suppliers.edit", { name: supplier.name })}
            className="-me-2 -mt-1.5"
          >
            <Pencil className="size-4" aria-hidden="true" />
          </Button>
        ) : null}
      </div>
      {supplier.technical_capabilities ? (
        <p dir="auto" className="text-sm text-ink rtl:text-right">
          {supplier.technical_capabilities}
        </p>
      ) : null}
      {Array.isArray(supplier.categories) && supplier.categories.length > 0 ? (
        <p className="text-xs text-muted">
          {supplier.categories.map((cat, index) => (
            <Fragment key={String(cat)}>
              {index > 0 ? " · " : null}
              <bdi>{String(cat)}</bdi>
            </Fragment>
          ))}
        </p>
      ) : null}
      <ul className="space-y-1.5 text-sm break-words text-muted [&_svg]:text-subtle">
        {place || supplier.address ? (
          <li className="flex items-start gap-2">
            <MapPin className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <bdi>{[supplier.address, place].filter(Boolean).join(" — ")}</bdi>
          </li>
        ) : null}
        {contact ? (
          <li className="flex items-start gap-2">
            <UserRound className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <bdi>{contact}</bdi>
          </li>
        ) : null}
        {supplier.email ? (
          <li className="flex items-start gap-2">
            <Mail className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <a
              href={`mailto:${supplier.email}`}
              className="min-w-0 font-medium break-all text-navy hover:text-racing"
              dir="ltr"
            >
              {supplier.email}
            </a>
          </li>
        ) : null}
        {supplier.phone ? (
          <li className="flex items-start gap-2">
            <Phone className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <a
              href={`tel:${supplier.phone.replace(/\s+/g, "")}`}
              className="min-w-0 font-medium break-all text-navy hover:text-racing"
              dir="ltr"
            >
              {supplier.phone}
            </a>
          </li>
        ) : null}
      </ul>
      {supplier.comments ? (
        <p dir="auto" className="rounded-md bg-canvas px-3 py-2 text-xs text-muted rtl:text-right">
          {supplier.comments}
        </p>
      ) : null}
      <p className="mt-auto flex flex-wrap gap-x-4 gap-y-1 border-t border-line pt-3 text-xs text-muted empty:hidden">
        {supplier.contacted_by ? (
          <span>
            {t("suppliers.contactedBy")}{" "}
            <bdi className="text-ink">
              {supplier.contacted_by.first_name} {supplier.contacted_by.last_name}
            </bdi>
          </span>
        ) : null}
        {supplier.average_lead_time_days !== null && supplier.average_lead_time_days !== undefined ? (
          <span>
            {t("suppliers.leadTime", {
              count: supplier.average_lead_time_days,
              shown: String(supplier.average_lead_time_days),
            })}
          </span>
        ) : null}
      </p>
    </li>
  );
}

/** The form's fields, as typed (strings), before they become the API's values. */
type SupplierValues = {
  name: string;
  type: string;
  status: string;
  technical_capabilities: string;
  city: string;
  country: string;
  address: string;
  contact_name: string;
  contact_role: string;
  email: string;
  phone: string;
  average_lead_time_days: string;
  partner_since: string;
  categories: string;
  comments: string;
};

/** Add a supplier, or change one (Operations). */
function SupplierForm({ supplier, onDone }: { supplier?: Supplier; onDone: () => void }) {
  const t = useTranslations("Purchasing");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const members = useMembers();
  const [values, setValues] = useState<SupplierValues>({
    name: supplier?.name ?? "",
    type: supplier?.type ?? "",
    status: supplier?.status ?? "pas_encore_envoyee",
    technical_capabilities: supplier?.technical_capabilities ?? "",
    city: supplier?.city ?? "",
    country: supplier?.country ?? "",
    address: supplier?.address ?? "",
    contact_name: supplier?.contact_name ?? "",
    contact_role: supplier?.contact_role ?? "",
    email: supplier?.email ?? "",
    phone: supplier?.phone ?? "",
    average_lead_time_days: supplier?.average_lead_time_days?.toString() ?? "",
    partner_since: supplier?.partner_since?.toString() ?? "",
    categories: Array.isArray(supplier?.categories) ? supplier.categories.join(", ") : "",
    comments: supplier?.comments ?? "",
  });
  const [contactedBy, setContactedBy] = useState<number | null>(supplier?.contacted_by?.id ?? null);
  const [problem, setProblem] = useState("");
  const set = (field: keyof SupplierValues) => (value: string) =>
    setValues((current) => ({ ...current, [field]: value }));

  const save = useMutation({
    mutationFn: (body: SupplierWrite) => (supplier ? updateSupplier(supplier.id, body) : createSupplier(body)),
    onSuccess: async () => {
      await refreshPurchasing(queryClient);
      onDone();
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!values.name.trim()) {
      setProblem(t("suppliers.nameMissing"));
      return;
    }
    setProblem("");
    const lead = values.average_lead_time_days.trim();
    const since = values.partner_since.trim();
    const parsedCategories = values.categories
      .split(",")
      .map((entry) => entry.trim())
      .filter(Boolean);
    save.mutate({
      ...values,
      name: values.name.trim(),
      type: (values.type || null) as SupplierType | null,
      status: values.status as SupplierStatus,
      average_lead_time_days: lead ? Number(lead) : null,
      partner_since: since ? Number(since) : null,
      categories: parsedCategories,
      contacted_by_id: contactedBy,
    });
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label={t("suppliers.name")}
          required
          value={values.name}
          onChange={(event) => set("name")(event.target.value)}
        />
        <SelectField
          label={t("suppliers.type")}
          value={values.type}
          onChange={(event) => set("type")(event.target.value)}
        >
          <option value="">{t("suppliers.noType")}</option>
          {SUPPLIER_TYPES.map((value) => (
            <option key={value} value={value}>
              {t(`supplierType.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("suppliers.status")}
          value={values.status}
          onChange={(event) => set("status")(event.target.value)}
        >
          {SUPPLIER_STATUSES.map((value) => (
            <option key={value} value={value}>
              {t(`supplierStatus.${value}`)}
            </option>
          ))}
        </SelectField>
        <TextField
          label={t("suppliers.city")}
          value={values.city}
          onChange={(event) => set("city")(event.target.value)}
        />
        <TextField
          label={t("suppliers.country")}
          value={values.country}
          onChange={(event) => set("country")(event.target.value)}
        />
        <TextField
          label={t("suppliers.leadTimeLabel")}
          type="number"
          min={0}
          step={1}
          inputMode="numeric"
          value={values.average_lead_time_days}
          onChange={(event) => set("average_lead_time_days")(event.target.value)}
        />
        <TextField
          label={t("suppliers.partnerSinceLabel")}
          type="number"
          min={1990}
          max={2100}
          step={1}
          inputMode="numeric"
          value={values.partner_since}
          onChange={(event) => set("partner_since")(event.target.value)}
        />
        <div className="sm:col-span-2">
          <TextField
            label={t("suppliers.categoriesLabel")}
            placeholder={t("suppliers.categoriesPlaceholder")}
            value={values.categories}
            onChange={(event) => set("categories")(event.target.value)}
          />
        </div>
      </div>
      <TextArea
        label={t("suppliers.capabilities")}
        rows={2}
        dir="auto"
        value={values.technical_capabilities}
        onChange={(event) => set("technical_capabilities")(event.target.value)}
      />
      <fieldset className="min-w-0 space-y-4 rounded-md border border-line px-4 pt-2 pb-4">
        <legend className="px-1 text-sm font-semibold text-ink">{t("suppliers.contacts")}</legend>
        <p className="mt-0! text-xs text-muted">{t("suppliers.contactsPrivacy")}</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("suppliers.contactName")}
            value={values.contact_name}
            onChange={(event) => set("contact_name")(event.target.value)}
          />
          <TextField
            label={t("suppliers.contactRole")}
            value={values.contact_role}
            onChange={(event) => set("contact_role")(event.target.value)}
          />
          <TextField
            label={t("suppliers.email")}
            type="email"
            valueDir="ltr"
            value={values.email}
            onChange={(event) => set("email")(event.target.value)}
          />
          <TextField
            label={t("suppliers.phone")}
            type="tel"
            valueDir="ltr"
            value={values.phone}
            onChange={(event) => set("phone")(event.target.value)}
          />
          <TextField
            label={t("suppliers.address")}
            value={values.address}
            onChange={(event) => set("address")(event.target.value)}
          />
          <SelectField
            label={t("suppliers.contactedByLabel")}
            value={contactedBy ?? ""}
            onChange={(event) => setContactedBy(event.target.value ? Number(event.target.value) : null)}
          >
            <option value="">{t("suppliers.nobody")}</option>
            {members.data
              ?.filter((member) => member.status !== "alumni")
              .map((member) => (
                <option key={member.id} value={member.id}>
                  {member.first_name} {member.last_name}
                </option>
              ))}
          </SelectField>
        </div>
      </fieldset>
      <TextArea
        label={t("suppliers.comments")}
        rows={2}
        dir="auto"
        value={values.comments}
        onChange={(event) => set("comments")(event.target.value)}
      />
      {problem || save.isError ? <Alert tone="error">{problem || errorText(save.error, tErrors)}</Alert> : null}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={save.isPending}>
          {supplier ? t("suppliers.save") : t("suppliers.create")}
        </Button>
        <Button variant="secondary" onClick={onDone}>
          {t("form.cancel")}
        </Button>
      </div>
    </form>
  );
}
