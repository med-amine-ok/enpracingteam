"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { deleteMember } from "@/features/members/api";
import { membersQueryKey } from "@/features/members/use-members";
import { errorText } from "@/lib/error-text";

const buttonClass =
  "inline-flex h-9 items-center rounded-md border px-3 text-2xs font-bold tracking-wider uppercase transition-colors disabled:opacity-60 sm:h-8";

/** The club admins delete a member, after a confirmation: for good if nothing in the ERP names them, else they
 * leave the team (account closed, memberships and projects ended) and their past work keeps their name. */
export function DeleteMemberButton({ memberId, name }: { memberId: number; name: string }) {
  const t = useTranslations("Directory");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const remove = useMutation({
    mutationFn: () => deleteMember(memberId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: membersQueryKey }),
  });

  if (!confirming) {
    return (
      <button
        type="button"
        onClick={() => setConfirming(true)}
        aria-label={t("deleteMemberOf", { name })}
        title={t("deleteMemberOf", { name })}
        // Quiet, at the end of the line: it is rarely used, and it is confirmed.
        className="ms-auto h-9 px-1 text-xs font-semibold text-racing-strong underline-offset-4 hover:underline sm:h-8"
      >
        {t("deleteMember")}
      </button>
    );
  }
  return (
    <div
      role="group"
      aria-label={t("deleteMemberOf", { name })}
      className="flex w-full flex-wrap items-center gap-2 rounded-md bg-racing-soft p-3"
    >
      <p className="w-full text-xs text-ink">{t("deleteMemberConfirmText", { name })}</p>
      <button
        type="button"
        disabled={remove.isPending}
        onClick={() => remove.mutate()}
        className={`${buttonClass} border-racing bg-racing text-white hover:bg-racing-strong`}
      >
        {t("deleteMemberConfirm")}
      </button>
      <button
        type="button"
        onClick={() => setConfirming(false)}
        className={`${buttonClass} border-line bg-surface text-ink hover:border-navy`}
      >
        {t("editCancel")}
      </button>
      {remove.isError ? (
        <p role="alert" className="w-full text-xs font-semibold text-racing-strong">
          {errorText(remove.error, tErrors)}
        </p>
      ) : null}
    </div>
  );
}
