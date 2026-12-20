"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Save, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { createOrgUnit, updateOrgUnit, type Member, type OrgUnit, type UnitType } from "@/features/members/api";
import { orgUnitsQueryKey } from "@/features/members/use-members";
import { errorText } from "@/lib/error-text";

const CREATABLE_TYPES: UnitType[] = [
  "club_department",
  "club_pole",
  "technical_team",
  "technical_department",
  "fs_department",
];

const textareaClass =
  "w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink shadow-xs focus:border-navy focus:ring-3 focus:ring-navy/10 focus:outline-none";

type Props = {
  /** Existing unit when editing; omitted when creating a new unit. */
  unit?: OrgUnit;
  units: OrgUnit[];
  members: Member[];
  /** Restrict allowed unit types & parents when the actor is a technical-team admin rather than a club admin. */
  isClubAdmin: boolean;
  technicalTeamIds?: number[];
  onDone: () => void;
};

export function OrgUnitForm({ unit, units, members, isClubAdmin, technicalTeamIds = [], onDone }: Props) {
  const t = useTranslations("OrgChart");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const descId = useId();
  const isEdit = Boolean(unit);

  const allowedTypes: UnitType[] = isClubAdmin ? CREATABLE_TYPES : ["technical_department", "fs_department"];
  const [name, setName] = useState(unit?.name ?? "");
  const [shortName, setShortName] = useState(unit?.short_name ?? "");
  const [type, setType] = useState<UnitType>(unit?.type ?? allowedTypes[0]);
  const [parentId, setParentId] = useState(unit?.parent != null ? String(unit.parent) : "");
  const [headMemberId, setHeadMemberId] = useState(unit?.head_member ? String(unit.head_member.id) : "");
  const [description, setDescription] = useState(unit?.description ?? "");
  const [isActive, setIsActive] = useState(unit?.is_active ?? true);

  const activeUnits = units
    .filter((item) => item.is_active !== false && item.id !== unit?.id)
    .filter((item) => isClubAdmin || technicalTeamIds.includes(item.id))
    .sort((a, b) => a.name.localeCompare(b.name));

  const activeMembers = members
    .filter((item) => item.status !== "alumni")
    .sort((a, b) => `${a.first_name} ${a.last_name}`.localeCompare(`${b.first_name} ${b.last_name}`));

  const save = useMutation({
    mutationFn: () => {
      if (unit) {
        return updateOrgUnit(unit.id, {
          name: name.trim(),
          short_name: shortName.trim(),
          description: description.trim(),
          ...(isClubAdmin ? { parent: parentId ? Number(parentId) : null, is_active: isActive } : {}),
          head_member_id: headMemberId ? Number(headMemberId) : null,
        });
      }
      return createOrgUnit({
        name: name.trim(),
        short_name: shortName.trim(),
        type,
        parent: parentId ? Number(parentId) : null,
        head_member_id: headMemberId ? Number(headMemberId) : null,
        description: description.trim(),
        is_active: true,
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: orgUnitsQueryKey });
      onDone();
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate();
  }

  return (
    <Card title={isEdit ? t("admin.editTitle") : t("admin.createTitle")}>
      <form onSubmit={submit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("admin.nameLabel")}
            required
            autoComplete="off"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <TextField
            label={t("admin.shortNameLabel")}
            maxLength={20}
            autoComplete="off"
            value={shortName}
            onChange={(event) => setShortName(event.target.value)}
          />
          {!isEdit ? (
            <SelectField
              label={t("admin.typeLabel")}
              required
              value={type}
              onChange={(event) => setType(event.target.value as UnitType)}
            >
              {allowedTypes.map((value) => (
                <option key={value} value={value}>
                  {t(`types.${value}`)}
                </option>
              ))}
            </SelectField>
          ) : null}
          {!isEdit || (isClubAdmin && unit?.type !== "root" && unit?.type !== "governing_body") ? (
            <SelectField
              label={t("admin.parentLabel")}
              value={parentId}
              onChange={(event) => setParentId(event.target.value)}
            >
              <option value="">{t("admin.parentAuto")}</option>
              {activeUnits.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </SelectField>
          ) : null}
          <SelectField
            label={t("admin.headLabel")}
            value={headMemberId}
            onChange={(event) => setHeadMemberId(event.target.value)}
          >
            <option value="">{t("admin.noHead")}</option>
            {activeMembers.map((person) => (
              <option key={person.id} value={person.id}>
                {person.first_name} {person.last_name}
              </option>
            ))}
          </SelectField>
          {isEdit && isClubAdmin && unit?.type !== "root" && unit?.type !== "governing_body" ? (
            <label className="flex items-center gap-2 self-end rounded-lg border border-line px-3 py-2.5 text-sm text-ink">
              <input type="checkbox" checked={isActive} onChange={(event) => setIsActive(event.target.checked)} />
              <span>{t("admin.activeLabel")}</span>
            </label>
          ) : null}
          <div className="space-y-1.5 sm:col-span-2">
            <label htmlFor={descId} className="block text-xs font-semibold tracking-widest text-muted uppercase">
              {t("admin.descriptionLabel")}
            </label>
            <textarea
              id={descId}
              rows={3}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              className={textareaClass}
            />
          </div>
        </div>
        {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" loading={save.isPending}>
            <Save className="size-4" aria-hidden="true" />
            {isEdit ? t("admin.save") : t("admin.create")}
          </Button>
          <Button type="button" variant="secondary" onClick={onDone}>
            <X className="size-4" aria-hidden="true" />
            {t("admin.cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
