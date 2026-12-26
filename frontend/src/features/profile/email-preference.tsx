"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { ALWAYS_EMAILED, EMAIL_TOPICS, updateMutedEmailTopics, type EmailTopic, type Me } from "@/features/auth/api";
import { meQueryKey } from "@/features/auth/use-me";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";

/** Which e-mails of the ERP the member receives, by subject (decision D-023): the notifications stay in the
 * ERP; the warnings and exclusions are always e-mailed. */
export function EmailPreference({ member }: { member: Me }) {
  const t = useTranslations("Profile");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [muted, setMuted] = useState<EmailTopic[]>(member.muted_email_topics);
  // Option B: only display email topics the backend exposes for this member (never shows "ranking" to unauthorized users).
  const availableTopics: EmailTopic[] =
    member.available_email_topics && member.available_email_topics.length > 0
      ? member.available_email_topics
      : EMAIL_TOPICS.filter((topic) => topic !== "ranking");
  const save = useMutation({
    mutationFn: (topics: EmailTopic[]) => updateMutedEmailTopics(topics),
    onSuccess: (_, topics) =>
      queryClient.setQueryData<Me | null>(meQueryKey, (me) => (me ? { ...me, muted_email_topics: topics } : me)),
  });

  function toggle(topic: EmailTopic) {
    save.reset();
    setMuted((current) => (current.includes(topic) ? current.filter((other) => other !== topic) : [...current, topic]));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate(availableTopics.filter((topic) => muted.includes(topic)));
  }

  return (
    <form onSubmit={submit}>
      <fieldset className="divide-y divide-line">
        <legend className="sr-only">{t("emailsTitle")}</legend>
        {availableTopics.map((topic) => {
          const always = ALWAYS_EMAILED.includes(topic);
          return (
            <label
              key={topic}
              className={cn(
                "relative flex min-h-12 items-center justify-between gap-4 px-4 py-2.5 text-sm text-ink sm:px-5",
                !always && "cursor-pointer transition-colors hover:bg-canvas",
              )}
            >
              <span>
                {t(`emailTopics.${topic}`)}
                {always ? <span className="mt-0.5 block text-xs text-muted">{t("emailsAlways")}</span> : null}
              </span>
              {always ? (
                // Always on: a padlock, not a switch that cannot move. Screen readers still hear "checked, disabled".
                <>
                  <input type="checkbox" className="sr-only" checked disabled readOnly />
                  <span className="grid w-11 shrink-0 place-items-center" aria-hidden="true">
                    <Lock className="size-4 text-muted" />
                  </span>
                </>
              ) : (
                <Switch checked={!muted.includes(topic)} onChange={() => toggle(topic)} />
              )}
            </label>
          );
        })}
      </fieldset>
      <div className="space-y-4 border-t border-line px-4 py-4 sm:px-5">
        {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
        {save.isSuccess ? <Alert tone="success">{t("emailsSaved")}</Alert> : null}
        <Button type="submit" loading={save.isPending}>
          {t("emailsSave")}
        </Button>
      </div>
    </form>
  );
}
