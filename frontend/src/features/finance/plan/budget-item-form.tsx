"use client";

/* eslint-disable @next/next/no-img-element -- Photos stream from the authenticated Django API endpoint or external spreadsheet URLs. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImageIcon, Trash2, Upload } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState, type ChangeEvent, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { textareaClass, useMoney } from "@/features/finance/finance-parts";
import { useSuppliers } from "@/features/purchasing/queries";
import { useProjects } from "@/features/work/queries";
import { errorText } from "@/lib/error-text";
import {
  BUDGET_PRIORITIES,
  BUDGET_STATUSES,
  ROV_SUB_BLOCKS,
  createPlanItem,
  deletePlanItemPhoto,
  resolvePlanPhotoSrc,
  updatePlanItem,
  uploadPlanItemPhoto,
  type BudgetBlock,
  type BudgetItem,
  type BudgetItemWrite,
  type BudgetPriority,
  type BudgetSponsorshipStatus,
  type BudgetSubBlock,
} from "./api";
import { refreshPlan } from "./queries";

type BudgetItemFormProps = {
  blocks: BudgetBlock[];
  item?: BudgetItem;
  defaultBlock?: string;
  onClose: () => void;
};

/** Create or edit a procurement budget item (editors only). The server computes the authoritative total_cost. */
export function BudgetItemForm({ blocks, item, defaultBlock, onClose }: BudgetItemFormProps) {
  const t = useTranslations("FinancePlan");
  const tErrors = useTranslations("Errors");
  const money = useMoney();
  const queryClient = useQueryClient();
  const projects = useProjects();
  const suppliers = useSuppliers();

  const descriptionId = useId();
  const notesId = useId();
  const photoInputId = useId();

  const initialBlock = item?.block ?? defaultBlock ?? blocks[0]?.code ?? "fs_ic_ev";
  const [block, setBlock] = useState(initialBlock);
  const [projectId, setProjectId] = useState<string>(item?.project ? String(item.project) : "");
  const [subBlock, setSubBlock] = useState<BudgetSubBlock | "">(item?.sub_block ?? "");
  const [category, setCategory] = useState(item?.category ?? "");
  const [name, setName] = useState(item?.name ?? "");
  const [description, setDescription] = useState(item?.description ?? "");
  const [quantity, setQuantity] = useState(item?.quantity ?? "1");
  const [unitPrice, setUnitPrice] = useState(item?.unit_price ?? "0");
  const [deliveryFee, setDeliveryFee] = useState(item?.delivery_fee ?? "0");
  const [supplier, setSupplier] = useState(item?.supplier ?? "");
  const [supplierRef, setSupplierRef] = useState<string>(item?.supplier_ref ? String(item.supplier_ref) : "");
  const [priority, setPriority] = useState<BudgetPriority>(item?.priority ?? "P1");
  const [status, setStatus] = useState<BudgetSponsorshipStatus>(
    (item?.status as BudgetSponsorshipStatus) ?? "unsecured",
  );
  const [photoUrl, setPhotoUrl] = useState(item?.photo_url ?? "");
  const [notes, setNotes] = useState(item?.notes ?? "");
  const [photoOverride, setPhotoOverride] = useState<string | null | undefined>(undefined);
  const [hasLocalPhoto, setHasLocalPhoto] = useState(item?.has_local_photo ?? false);
  const [photoError, setPhotoError] = useState("");
  const [validationError, setValidationError] = useState("");

  const qNum = Number(quantity) || 0;
  const uNum = Number(unitPrice) || 0;
  const dNum = Number(deliveryFee) || 0;
  const previewTotal = Math.max(0, qNum * uNum + dNum);

  const save = useMutation({
    mutationFn: (body: BudgetItemWrite) => (item ? updatePlanItem(item.id, body) : createPlanItem(body)),
    onSuccess: async () => {
      await refreshPlan(queryClient);
      onClose();
    },
  });

  const uploadPhoto = useMutation({
    mutationFn: (file: File) => {
      if (!item) {
        throw new Error("Save the item before uploading a photo.");
      }
      return uploadPlanItemPhoto(item.id, file);
    },
    onSuccess: async (res) => {
      setPhotoError("");
      setPhotoOverride(res.photo ?? null);
      setHasLocalPhoto(true);
      await refreshPlan(queryClient);
    },
    onError: (err) => {
      setPhotoError(errorText(err, tErrors));
    },
  });

  const removePhoto = useMutation({
    mutationFn: () => {
      if (!item) {
        throw new Error("No item selected.");
      }
      return deletePlanItemPhoto(item.id);
    },
    onSuccess: async (res) => {
      setPhotoError("");
      setPhotoOverride(res.photo ?? null);
      setHasLocalPhoto(false);
      await refreshPlan(queryClient);
    },
    onError: (err) => {
      setPhotoError(errorText(err, tErrors));
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim() || !category.trim()) {
      setValidationError(t("form.requiredError"));
      return;
    }
    setValidationError("");
    const body: BudgetItemWrite = {
      block,
      project: projectId ? Number(projectId) : null,
      sub_block: block === "mate_rov" ? subBlock : "",
      category: category.trim(),
      name: name.trim(),
      description: description.trim(),
      quantity: quantity.trim() || "1",
      unit_price: unitPrice.trim() || "0",
      delivery_fee: deliveryFee.trim() || "0",
      supplier: supplier.trim(),
      supplier_ref: supplierRef ? Number(supplierRef) : null,
      priority,
      status,
      photo_url: photoUrl.trim() || null,
      notes: notes.trim(),
    };
    save.mutate(body);
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setPhotoError(t("photo.tooLarge"));
      return;
    }
    setPhotoError("");
    uploadPhoto.mutate(file);
  }

  const effectivePhoto = photoOverride !== undefined ? photoOverride : (item?.photo ?? null);
  const resolvedPhotoSrc = resolvePlanPhotoSrc(effectivePhoto);

  return (
    <section className="space-y-5 rounded-xl border border-navy/30 bg-surface p-5 shadow-card sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-ink">
          {item ? t("form.editTitle", { name: item.name }) : t("form.newTitle")}
        </h2>
        <p className="text-xs text-muted">{t("form.serverTotalHint")}</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div className="grid gap-4 sm:grid-cols-3">
          <SelectField
            label={t("form.block")}
            value={block}
            onChange={(event) => {
              const nextBlock = event.target.value;
              setBlock(nextBlock);
              if (nextBlock !== "mate_rov") {
                setSubBlock("");
              }
            }}
          >
            {blocks.map((b) => (
              <option key={b.code} value={b.code}>
                {b.name}
              </option>
            ))}
          </SelectField>

          <SelectField
            label={t("form.project")}
            value={projectId}
            onChange={(event) => setProjectId(event.target.value)}
          >
            <option value="">{t("form.noProject")}</option>
            {(projects.data ?? []).map((proj) => (
              <option key={proj.id} value={proj.id}>
                {proj.name}
              </option>
            ))}
          </SelectField>

          {block === "mate_rov" ? (
            <SelectField
              label={t("form.subBlock")}
              value={subBlock}
              onChange={(event) => setSubBlock(event.target.value as BudgetSubBlock | "")}
            >
              <option value="">{t("form.noSubBlock")}</option>
              {ROV_SUB_BLOCKS.map((sb) => (
                <option key={sb} value={sb}>
                  {t(`subBlock.${sb}`)}
                </option>
              ))}
            </SelectField>
          ) : (
            <TextField
              label={t("form.category")}
              required
              value={category}
              onChange={(event) => setCategory(event.target.value)}
            />
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {block === "mate_rov" ? (
            <TextField
              label={t("form.category")}
              required
              value={category}
              onChange={(event) => setCategory(event.target.value)}
            />
          ) : null}
          <div className={block === "mate_rov" ? "" : "sm:col-span-2"}>
            <TextField label={t("form.name")} required value={name} onChange={(event) => setName(event.target.value)} />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-4">
          <TextField
            label={t("form.quantity")}
            type="number"
            min={0}
            step="0.01"
            inputMode="decimal"
            value={quantity}
            onChange={(event) => setQuantity(event.target.value)}
          />
          <TextField
            label={t("form.unitPrice")}
            type="number"
            min={0}
            step="0.01"
            inputMode="decimal"
            value={unitPrice}
            onChange={(event) => setUnitPrice(event.target.value)}
          />
          <TextField
            label={t("form.deliveryFee")}
            type="number"
            min={0}
            step="0.01"
            inputMode="decimal"
            value={deliveryFee}
            onChange={(event) => setDeliveryFee(event.target.value)}
          />
          <div className="flex flex-col justify-end rounded-lg border border-line bg-canvas px-3 py-2">
            <span className="text-[11px] font-semibold tracking-wider text-muted uppercase">
              {t("form.previewTotal")}
            </span>
            <span className="text-base font-semibold text-ink tabular-nums" dir="ltr">
              {money(previewTotal)}
            </span>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-4">
          <TextField
            label={t("form.supplier")}
            value={supplier}
            onChange={(event) => setSupplier(event.target.value)}
          />
          <SelectField
            label={t("form.supplierRef")}
            value={supplierRef}
            onChange={(event) => setSupplierRef(event.target.value)}
          >
            <option value="">{t("form.noSupplierRef")}</option>
            {(suppliers.data ?? []).map((sup) => (
              <option key={sup.id} value={sup.id}>
                {sup.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("form.priority")}
            value={priority}
            onChange={(event) => setPriority(event.target.value as BudgetPriority)}
          >
            {BUDGET_PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("form.status")}
            value={status}
            onChange={(event) => setStatus(event.target.value as BudgetSponsorshipStatus)}
          >
            {BUDGET_STATUSES.map((st) => (
              <option key={st} value={st}>
                {t(`status.${st}`)}
              </option>
            ))}
          </SelectField>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label htmlFor={descriptionId} className="block text-xs font-semibold tracking-widest text-muted uppercase">
              {t("form.description")}
            </label>
            <textarea
              id={descriptionId}
              rows={2}
              dir="auto"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              className={textareaClass}
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor={notesId} className="block text-xs font-semibold tracking-widest text-muted uppercase">
              {t("form.notes")}
            </label>
            <textarea
              id={notesId}
              rows={2}
              dir="auto"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              className={textareaClass}
            />
          </div>
        </div>

        <TextField
          label={t("form.photoUrl")}
          type="url"
          valueDir="ltr"
          placeholder="https://…"
          value={photoUrl}
          onChange={(event) => setPhotoUrl(event.target.value)}
        />

        {item ? (
          <div className="flex flex-wrap items-center gap-4 rounded-lg border border-line bg-canvas p-3">
            {resolvedPhotoSrc ? (
              <img
                src={resolvedPhotoSrc}
                alt={item.name}
                className="size-16 rounded-lg border border-line object-cover"
              />
            ) : (
              <span className="grid size-16 place-items-center rounded-lg border border-dashed border-line bg-surface text-muted">
                <ImageIcon className="size-6" aria-hidden="true" />
              </span>
            )}
            <div className="min-w-0 flex-1 space-y-1">
              <p className="text-xs font-semibold tracking-wider text-muted uppercase">{t("photo.title")}</p>
              <p className="text-xs text-muted">{t("photo.hint")}</p>
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <label
                  htmlFor={photoInputId}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink shadow-xs hover:bg-canvas"
                >
                  <Upload className="size-3.5" aria-hidden="true" />
                  {uploadPhoto.isPending ? t("photo.uploading") : t("photo.upload")}
                </label>
                <input
                  id={photoInputId}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="sr-only"
                  onChange={handleFileChange}
                  disabled={uploadPhoto.isPending}
                />
                {hasLocalPhoto ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    loading={removePhoto.isPending}
                    onClick={() => removePhoto.mutate()}
                  >
                    <Trash2 className="size-3.5" aria-hidden="true" />
                    {t("photo.remove")}
                  </Button>
                ) : null}
              </div>
              {photoError ? <Alert tone="error">{photoError}</Alert> : null}
            </div>
          </div>
        ) : null}

        {validationError || save.isError ? (
          <Alert tone="error">{validationError || errorText(save.error, tErrors)}</Alert>
        ) : null}

        <div className="flex flex-wrap gap-2">
          <Button type="submit" loading={save.isPending}>
            {item ? t("form.save") : t("form.create")}
          </Button>
          <Button type="button" variant="secondary" onClick={onClose}>
            {t("form.cancel")}
          </Button>
        </div>
      </form>
    </section>
  );
}
