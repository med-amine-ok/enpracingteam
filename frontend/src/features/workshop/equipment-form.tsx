"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useRouter } from "@/i18n/navigation";
import { ApiError } from "@/lib/api/errors";
import { errorText } from "@/lib/error-text";
import {
  CATEGORIES,
  CONDITIONS,
  SETTABLE_STATUSES,
  createEquipment,
  updateEquipment,
  type EquipmentCategory,
  type EquipmentCondition,
  type EquipmentDetail,
  type SettableStatus,
} from "./api";
import { refreshWorkshop, useWorkshopRights } from "./queries";

type EquipmentFormProps = {
  /** The item to change; a new one when absent. */
  equipment?: EquipmentDetail;
  onSaved: (equipment: EquipmentDetail) => void;
  onCancel?: () => void;
};

/** Add or change an item (the equipment managers). Its status is set here, except "borrowed" (the loans). */
export function EquipmentForm({ equipment, onSaved, onCancel }: EquipmentFormProps) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [name, setName] = useState(equipment?.name ?? "");
  const [reference, setReference] = useState(equipment?.reference ?? "");
  const [serial, setSerial] = useState(equipment?.serial_number ?? "");
  const [condition, setCondition] = useState<EquipmentCondition | "">(equipment?.condition ?? "");
  const [category, setCategory] = useState<EquipmentCategory>(equipment?.category ?? "machine");
  const [location, setLocation] = useState(equipment?.location ?? "");
  const [description, setDescription] = useState(equipment?.description ?? "");
  const [certification, setCertification] = useState(equipment?.requires_certification ?? false);
  const [loanable, setLoanable] = useState(equipment?.loanable ?? true);
  const [purchased, setPurchased] = useState(equipment?.purchased_at ?? "");
  const lent = equipment?.status === "borrowed";
  const [status, setStatus] = useState<SettableStatus>(
    SETTABLE_STATUSES.find((value) => value === equipment?.status) ?? "available",
  );

  const save = useMutation({
    mutationFn: () => {
      const body = {
        name: name.trim(),
        ...(reference.trim() || equipment?.reference ? { reference: reference.trim() } : {}),
        ...(serial.trim() || equipment?.serial_number ? { serial_number: serial.trim() } : {}),
        category,
        ...(condition || equipment?.condition ? { condition } : {}),
        location,
        description,
        requires_certification: certification,
        loanable,
        purchased_at: purchased || null,
        ...(equipment && !lent ? { status } : {}),
      };
      return equipment ? updateEquipment(equipment.id, body) : createEquipment(body);
    },
    onSuccess: async (saved) => {
      await refreshWorkshop(queryClient);
      onSaved(saved);
    },
  });

  return (
    <form
      className="space-y-5"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (name.trim()) {
          save.mutate();
        }
      }}
    >
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <TextField
        label={t("nameLabel")}
        required
        maxLength={255}
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label={t("categoryLabel")}
          value={category}
          onChange={(event) => setCategory(event.target.value as EquipmentCategory)}
        >
          {CATEGORIES.map((value) => (
            <option key={value} value={value}>
              {t(`category.${value}`)}
            </option>
          ))}
        </SelectField>
        <TextField label={t("locationLabel")} value={location} onChange={(event) => setLocation(event.target.value)} />
        <TextField
          label={t("referenceLabel")}
          maxLength={150}
          valueDir="ltr"
          value={reference}
          onChange={(event) => setReference(event.target.value)}
        />
        <TextField
          label={t("serialLabel")}
          maxLength={150}
          valueDir="ltr"
          value={serial}
          onChange={(event) => setSerial(event.target.value)}
        />
        <SelectField
          label={t("itemConditionLabel")}
          value={condition}
          onChange={(event) => setCondition(event.target.value as EquipmentCondition | "")}
        >
          <option value="">{t("conditionUnknown")}</option>
          {CONDITIONS.map((value) => (
            <option key={value} value={value}>
              {t(`itemCondition.${value}`)}
            </option>
          ))}
        </SelectField>
        <TextField
          label={t("purchasedLabel")}
          type="date"
          value={purchased}
          onChange={(event) => setPurchased(event.target.value)}
        />
        {equipment && !lent ? (
          <SelectField
            label={t("statusLabel")}
            value={status}
            onChange={(event) => setStatus(event.target.value as SettableStatus)}
          >
            {SETTABLE_STATUSES.map((value) => (
              <option key={value} value={value}>
                {t(`status.${value}`)}
              </option>
            ))}
          </SelectField>
        ) : null}
      </div>
      <TextArea
        label={t("descriptionLabel")}
        rows={3}
        dir="auto"
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      <div className="divide-y divide-line rounded-md border border-line bg-canvas">
        <label className="flex cursor-pointer items-start gap-3 px-4 py-3 text-sm text-ink">
          <input
            type="checkbox"
            className="mt-0.5 size-4 shrink-0 accent-navy"
            checked={certification}
            onChange={(event) => setCertification(event.target.checked)}
          />
          <span className="min-w-0">
            <span className="font-medium">{t("requiresCertificationLabel")}</span>{" "}
            <span className="block text-xs text-muted">{t("requiresCertificationHint")}</span>
          </span>
        </label>
        <label className="flex cursor-pointer items-start gap-3 px-4 py-3 text-sm font-medium text-ink">
          <input
            type="checkbox"
            className="mt-0.5 size-4 shrink-0 accent-navy"
            checked={loanable}
            onChange={(event) => setLoanable(event.target.checked)}
          />
          {t("loanableLabel")}
        </label>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={save.isPending} disabled={!name.trim()}>
          {equipment ? t("save") : t("create")}
        </Button>
        {onCancel ? (
          <Button variant="secondary" onClick={onCancel}>
            {t("cancel")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}

export function NewEquipment() {
  const t = useTranslations("Workshop");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const router = useRouter();
  const rights = useWorkshopRights();
  return (
    <PageShell className="max-w-4xl">
      <BackLink href="/workshop">{t("title")}</BackLink>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("newTitle")} description={t("newIntro")} />
      <Card>
        {rights.isPending ? (
          <LinesPlaceholder lines={4} />
        ) : rights.data && !rights.data.manage ? (
          <Alert tone="info">{errorText(new ApiError(403, ""), tErrors)}</Alert>
        ) : (
          <EquipmentForm onSaved={(saved) => router.replace(`/workshop/${saved.id}`)} />
        )}
      </Card>
    </PageShell>
  );
}
