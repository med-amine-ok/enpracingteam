"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/text-field";
import { updateRaceNumber, type Me } from "@/features/auth/api";
import { meQueryKey } from "@/features/auth/use-me";
import { useMemberLivery } from "@/features/members/use-member-livery";
import { errorText } from "@/lib/error-text";

/** The member's number on their driver card (1 to 99), chosen by them; two members of the team never share one. */
export function RaceNumberPreference({ member }: { member: Me }) {
  const t = useTranslations("Profile");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const mine = useMemberLivery();
  const [value, setValue] = useState(member.race_number ? String(member.race_number) : "");
  const [outOfRange, setOutOfRange] = useState(false);
  const save = useMutation({
    mutationFn: (number: number | null) => updateRaceNumber(number),
    onSuccess: (_, number) => {
      setValue(number ? String(number) : "");
      queryClient.setQueryData<Me | null>(meQueryKey, (me) => (me ? { ...me, race_number: number } : me));
    },
  });

  function choose(event: FormEvent) {
    event.preventDefault();
    const number = Number(value);
    const valid = Number.isInteger(number) && number >= 1 && number <= 99;
    setOutOfRange(!valid);
    if (valid) {
      save.mutate(number);
    }
  }

  return (
    <form className="space-y-4" onSubmit={choose} noValidate>
      <div className="flex items-start gap-5">
        {/* As on their card in the directory, in their department's colour (its shade that can be read on white). */}
        <span
          className="heading mt-6.5 grid h-11 min-w-14 shrink-0 place-items-center text-6xl leading-none font-extrabold text-navy tabular-nums"
          style={{ color: mine?.colours.text }}
          aria-hidden="true"
        >
          {member.race_number ?? "—"}
        </span>
        <div className="flex min-w-0 flex-1 flex-wrap items-end gap-3">
          <div className="max-w-44 min-w-0 flex-1 basis-32">
            <TextField
              label={t("raceNumber")}
              type="number"
              inputMode="numeric"
              min={1}
              max={99}
              value={value}
              aria-invalid={outOfRange || undefined}
              onChange={(event) => setValue(event.target.value)}
            />
          </div>
          <Button type="submit" variant="secondary" loading={save.isPending}>
            {t("raceSave")}
          </Button>
          {member.race_number ? (
            <Button type="button" variant="secondary" disabled={save.isPending} onClick={() => save.mutate(null)}>
              {t("raceClear")}
            </Button>
          ) : null}
        </div>
      </div>
      {outOfRange ? <Alert tone="error">{t("raceRange")}</Alert> : null}
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      {save.isSuccess ? <Alert tone="success">{t("raceSaved")}</Alert> : null}
    </form>
  );
}
