"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useMembers } from "@/features/members/use-members";
import type { Currency } from "@/features/purchasing/api";
import { useProjects } from "@/features/work/queries";
import { errorText } from "@/lib/error-text";
import { PanelButtons, PanelFrame } from "../expense-row";
import {
  changeSponsor,
  createSponsor,
  SPONSOR_STATUSES,
  SPONSOR_TYPES,
  type Sponsorship,
  type SponsorshipStatus,
  type SponsorshipType,
  type SponsorshipWrite,
} from "./api";
import { refreshSponsors, useSponsorPacks } from "./queries";
import { CurrencyField } from "./sponsor-packs";

/** Somebody who has no account in the ERP: only the name is kept. */
const SOMEBODY_ELSE = "other";
const AGREED: SponsorshipStatus[] = ["confirmed", "received", "ended"];

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="min-w-0 space-y-4 border-t border-line pt-4">
      <legend className="sr-only">{title}</legend>
      <p aria-hidden="true" className="eyebrow">
        {title}
      </p>
      {children}
    </fieldset>
  );
}

/** A new sponsor, or the changes of one. The amounts asked for follow what it offers. */
export function SponsorForm({
  sponsor,
  onClose,
  onSaved,
}: {
  sponsor?: Sponsorship;
  onClose: () => void;
  onSaved?: (id: number) => void;
}) {
  const t = useTranslations("Sponsors");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const members = useMembers();
  const projects = useProjects();
  const packs = useSponsorPacks();
  const [name, setName] = useState(sponsor?.sponsor_name ?? "");
  const [status, setStatus] = useState<SponsorshipStatus>(sponsor?.status ?? "prospect");
  const [pack, setPack] = useState(sponsor?.pack ?? "");
  const [types, setTypes] = useState<SponsorshipType[]>(sponsor?.types ?? []);
  const [amount, setAmount] = useState(sponsor?.amount ? String(Number(sponsor.amount)) : "");
  const [support, setSupport] = useState(sponsor?.in_kind_description ?? "");
  const [value, setValue] = useState(sponsor?.estimated_value ? String(Number(sponsor.estimated_value)) : "");
  const [currency, setCurrency] = useState<Currency>(sponsor?.currency ?? "DZD");
  const [contactName, setContactName] = useState(sponsor?.contact_name ?? "");
  const [contactPhone, setContactPhone] = useState(sponsor?.contact_phone ?? "");
  const [contactEmail, setContactEmail] = useState(sponsor?.contact_email ?? "");
  const [charge, setCharge] = useState(
    sponsor?.managed_by ? String(sponsor.managed_by.id) : sponsor?.managed_by_name ? SOMEBODY_ELSE : "",
  );
  const [chargeName, setChargeName] = useState(sponsor?.managed_by_name ?? "");
  const [confirmedAt, setConfirmedAt] = useState(sponsor?.confirmed_at ?? "");
  const [endsAt, setEndsAt] = useState(sponsor?.agreement_ends_at ?? "");
  const [followUpAt, setFollowUpAt] = useState(sponsor?.next_follow_up_at ?? "");
  const [supported, setSupported] = useState(
    sponsor?.projects.map(({ id, name: title }) => ({ id, name: title })) ?? [],
  );
  const [notes, setNotes] = useState(sponsor?.notes ?? "");

  const givesMoney = types.includes("finances");
  const givesOther = types.some((type) => type !== "finances");
  const agreed = AGREED.includes(status);
  const valid =
    name.trim() !== "" &&
    (!givesMoney || amount === "" || Number(amount) >= 0) &&
    (!givesOther || value === "" || Number(value) >= 0) &&
    (charge !== SOMEBODY_ELSE || chargeName.trim() !== "");

  const save = useMutation({
    mutationFn: () => {
      const body: SponsorshipWrite = {
        sponsor_name: name.trim(),
        status,
        pack: pack || null,
        types,
        amount: givesMoney && amount !== "" ? amount : null,
        in_kind_description: support.trim(),
        estimated_value: givesOther && value !== "" ? value : null,
        currency,
        contact_name: contactName.trim(),
        contact_phone: contactPhone.trim(),
        contact_email: contactEmail.trim(),
        // The day of the agreement: today when the server is not told, once the sponsor has agreed.
        ...(agreed && (confirmedAt || sponsor) ? { confirmed_at: confirmedAt || null } : {}),
        agreement_ends_at: endsAt || null,
        next_follow_up_at: followUpAt || null,
        project_ids: supported.map((project) => project.id),
        notes: notes.trim(),
        // Said by nobody: a new sponsor is followed by the one who adds it.
        ...(charge === SOMEBODY_ELSE
          ? { managed_by_name: chargeName.trim() }
          : charge
            ? { managed_by_id: Number(charge) }
            : sponsor
              ? { managed_by_id: null, managed_by_name: "" }
              : {}),
      };
      return sponsor ? changeSponsor(sponsor.id, body) : createSponsor(body);
    },
    onSuccess: async (saved) => {
      onSaved?.(saved.id);
      onClose();
      await refreshSponsors(queryClient);
    },
  });

  return (
    <PanelFrame
      card
      title={sponsor ? t("form.editTitle") : t("form.newTitle")}
      onSubmit={(event) => {
        event.preventDefault();
        if (valid) {
          save.mutate();
        }
      }}
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="sm:col-span-2">
          <TextField
            label={t("form.company")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={255}
            required
            autoFocus
          />
        </div>
        <SelectField
          label={t("table.status")}
          value={status}
          onChange={(event) => setStatus(event.target.value as SponsorshipStatus)}
        >
          {sponsor?.status === "declined" ? <option value="declined">{t("status.declined")}</option> : null}
          {SPONSOR_STATUSES.map((choice) => (
            <option key={choice} value={choice}>
              {t(`status.${choice}`)}
            </option>
          ))}
        </SelectField>
        <SelectField label={t("table.pack")} value={pack} onChange={(event) => setPack(event.target.value)}>
          <option value="">{t("totals.noPack")}</option>
          {(packs.data?.map((one) => one.code) ?? (pack ? [pack] : [])).map((code) => (
            <option key={code} value={code}>
              {code}
            </option>
          ))}
        </SelectField>
      </div>

      <Part title={t("form.offerPart")}>
        <div role="group" aria-label={t("form.types")} className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
          {SPONSOR_TYPES.map((type) => (
            <label
              key={type}
              className="flex cursor-pointer items-center gap-2.5 rounded-md border border-line bg-surface px-3 py-2.5 text-sm text-ink transition-colors hover:border-navy/50 has-[:checked]:border-navy has-[:checked]:bg-navy/5"
            >
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-navy"
                checked={types.includes(type)}
                onChange={(event) =>
                  setTypes(event.target.checked ? [...types, type] : types.filter((one) => one !== type))
                }
              />
              <span className="min-w-0">{t(`type.${type}`)}</span>
            </label>
          ))}
        </div>
        {types.length === 0 ? <p className="text-xs text-muted">{t("form.typesHint")}</p> : null}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {givesMoney ? (
            <TextField
              label={t("form.amount")}
              type="number"
              min={0}
              step="any"
              inputMode="decimal"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
            />
          ) : null}
          {givesOther ? (
            <TextField
              label={t("form.estimatedValue")}
              type="number"
              min={0}
              step="any"
              inputMode="decimal"
              value={value}
              onChange={(event) => setValue(event.target.value)}
            />
          ) : null}
          {givesMoney || givesOther ? <CurrencyField value={currency} onChange={setCurrency} /> : null}
        </div>
        {givesMoney && givesOther ? <p className="text-xs text-muted">{t("form.valueHint")}</p> : null}
        {givesOther || support ? (
          <TextArea
            label={t("form.support")}
            hint={t("form.supportHint")}
            rows={2}
            dir="auto"
            value={support}
            onChange={(event) => setSupport(event.target.value)}
          />
        ) : null}
      </Part>

      <Part title={t("form.contactPart")}>
        <div className="grid gap-4 sm:grid-cols-3">
          <TextField
            label={t("form.contactName")}
            value={contactName}
            onChange={(event) => setContactName(event.target.value)}
          />
          <TextField
            label={t("form.contactPhone")}
            type="tel"
            valueDir="ltr"
            value={contactPhone}
            onChange={(event) => setContactPhone(event.target.value)}
          />
          <TextField
            label={t("form.contactEmail")}
            type="email"
            valueDir="ltr"
            value={contactEmail}
            onChange={(event) => setContactEmail(event.target.value)}
          />
        </div>
      </Part>

      <Part title={t("form.followPart")}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <SelectField label={t("table.inCharge")} value={charge} onChange={(event) => setCharge(event.target.value)}>
            <option value="">{sponsor ? t("form.nobody") : t("form.me")}</option>
            <option value={SOMEBODY_ELSE}>{t("form.somebodyElse")}</option>
            {members.data
              ?.filter((member) => member.status !== "alumni" || String(member.id) === charge)
              .map((member) => (
                <option key={member.id} value={member.id}>
                  {member.first_name} {member.last_name}
                </option>
              ))}
          </SelectField>
          {charge === SOMEBODY_ELSE ? (
            <TextField
              label={t("form.somebodyElseName")}
              value={chargeName}
              onChange={(event) => setChargeName(event.target.value)}
              maxLength={150}
              required
            />
          ) : null}
          <TextField
            label={t("form.followUpAt")}
            type="date"
            value={followUpAt}
            onChange={(event) => setFollowUpAt(event.target.value)}
          />
          {agreed ? (
            <TextField
              label={t("table.confirmedAt")}
              type="date"
              value={confirmedAt}
              onChange={(event) => setConfirmedAt(event.target.value)}
            />
          ) : null}
          <TextField
            label={t("table.endsAt")}
            type="date"
            value={endsAt}
            min={agreed ? confirmedAt || undefined : undefined}
            onChange={(event) => setEndsAt(event.target.value)}
          />
        </div>
        {agreed && !confirmedAt ? <p className="text-xs text-muted">{t("form.dated")}</p> : null}
        <div className="space-y-2">
          <div className="sm:max-w-md">
            <SelectField
              label={t("form.projects")}
              value=""
              onChange={(event) => {
                const chosen = projects.data?.find((project) => String(project.id) === event.target.value);
                if (chosen) {
                  setSupported([...supported, { id: chosen.id, name: chosen.name }]);
                }
              }}
            >
              <option value="">{t("form.addProject")}</option>
              {projects.data
                ?.filter((project) => !supported.some((one) => one.id === project.id))
                .map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
            </SelectField>
          </div>
          {supported.length > 0 ? (
            <ul className="flex flex-wrap gap-2">
              {supported.map((project) => (
                <li key={project.id}>
                  <button
                    type="button"
                    aria-label={t("form.removeProject", { project: project.name })}
                    onClick={() => setSupported(supported.filter((one) => one.id !== project.id))}
                    className="inline-flex min-h-9 items-center gap-1.5 rounded-md border border-line bg-canvas px-2.5 text-sm text-ink hover:border-racing hover:text-racing"
                  >
                    <bdi>{project.name}</bdi>
                    <X className="size-3.5" aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <TextArea
          label={t("table.notes")}
          rows={3}
          dir="auto"
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
        />
      </Part>

      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <PanelButtons
        confirm={sponsor ? t("form.save") : t("form.create")}
        pending={save.isPending}
        disabled={!valid}
        onClose={onClose}
      />
    </PanelFrame>
  );
}
