"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { CURRENCIES, type Currency } from "@/features/purchasing/api";
import { errorText } from "@/lib/error-text";
import { PanelButtons, PanelFrame } from "../expense-row";
import { changeSponsorPack, type SponsorPack } from "./api";
import { refreshSponsors, useSponsorPacks } from "./queries";
import { useAmount } from "./sponsor-parts";

/** The five packs: from which value, and what the sponsor receives. Operations and the admins fill them. */
export function SponsorPacks() {
  const t = useTranslations("Sponsors");
  const packs = useSponsorPacks();
  const [editing, setEditing] = useState<SponsorPack | null>(null);
  return (
    <Card title={t("packs.title")} description={t("packs.intro")}>
      {packs.isError ? (
        <LoadError error={packs.error} />
      ) : !packs.data ? (
        <LinesPlaceholder lines={3} />
      ) : (
        <div className="space-y-4">
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {packs.data.map((pack) => (
              <PackCard key={pack.code} pack={pack} onEdit={() => setEditing(pack)} />
            ))}
          </ul>
          {editing ? <PackForm key={editing.code} pack={editing} onClose={() => setEditing(null)} /> : null}
        </div>
      )}
    </Card>
  );
}

function PackCard({ pack, onEdit }: { pack: SponsorPack; onEdit: () => void }) {
  const t = useTranslations("Sponsors");
  const amount = useAmount();
  const empty = !pack.minimum_value && !pack.benefits && !pack.notes;
  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-md border border-line bg-canvas p-3.5 text-sm">
      <div className="flex items-center justify-between gap-2">
        <h3 dir="ltr" className="font-display text-2xl leading-none font-bold text-navy">
          {pack.code}
        </h3>
        <Button
          variant="ghost"
          size="sm"
          className="-me-2 px-2"
          onClick={onEdit}
          aria-label={t("packs.edit", { pack: pack.code })}
        >
          <Pencil className="size-4" aria-hidden="true" />
        </Button>
      </div>
      {empty ? <p className="text-muted">{t("packs.empty")}</p> : null}
      {pack.minimum_value ? (
        <p className="font-semibold text-ink">
          {t("packs.from", { amount: amount(pack.minimum_value, pack.currency ?? "DZD") })}
        </p>
      ) : null}
      {pack.benefits ? (
        <p dir="auto" className="break-words whitespace-pre-line text-ink rtl:text-right">
          {pack.benefits}
        </p>
      ) : null}
      {pack.notes ? (
        <p dir="auto" className="text-xs break-words whitespace-pre-line text-muted rtl:text-right">
          {pack.notes}
        </p>
      ) : null}
    </li>
  );
}

function PackForm({ pack, onClose }: { pack: SponsorPack; onClose: () => void }) {
  const t = useTranslations("Sponsors");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [minimum, setMinimum] = useState(pack.minimum_value ? String(Number(pack.minimum_value)) : "");
  const [currency, setCurrency] = useState<Currency>(pack.currency ?? "DZD");
  const [benefits, setBenefits] = useState(pack.benefits ?? "");
  const [notes, setNotes] = useState(pack.notes ?? "");
  const save = useMutation({
    mutationFn: () =>
      changeSponsorPack(pack.code, {
        minimum_value: minimum === "" ? null : minimum,
        currency,
        benefits: benefits.trim(),
        notes: notes.trim(),
      }),
    onSuccess: async () => {
      onClose();
      await refreshSponsors(queryClient);
    },
  });
  return (
    <PanelFrame
      title={t("packs.editTitle", { pack: pack.code })}
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <p className="text-sm text-muted">{t("packs.editHint")}</p>
      <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_8rem] lg:max-w-lg">
        <TextField
          label={t("packs.minimum")}
          type="number"
          min={0}
          inputMode="decimal"
          value={minimum}
          onChange={(event) => setMinimum(event.target.value)}
          autoFocus
        />
        <CurrencyField value={currency} onChange={setCurrency} />
      </div>
      <TextArea
        label={t("packs.benefits")}
        rows={3}
        dir="auto"
        value={benefits}
        onChange={(event) => setBenefits(event.target.value)}
      />
      <TextArea
        label={t("form.notes")}
        rows={2}
        dir="auto"
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
      />
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <PanelButtons
        confirm={t("form.save")}
        pending={save.isPending}
        disabled={minimum !== "" && Number(minimum) < 0}
        onClose={onClose}
      />
    </PanelFrame>
  );
}

export function CurrencyField({ value, onChange }: { value: Currency; onChange: (currency: Currency) => void }) {
  const t = useTranslations("Sponsors");
  return (
    <SelectField
      label={t("form.currency")}
      value={value}
      onChange={(event) => onChange(event.target.value as Currency)}
    >
      {CURRENCIES.map((currency) => (
        <option key={currency} value={currency}>
          {currency === "DZD" ? "DA" : currency}
        </option>
      ))}
    </SelectField>
  );
}
