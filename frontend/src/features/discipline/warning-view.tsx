"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CalendarDays } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageShell } from "@/components/ui/page-shell";
import { TextArea } from "@/components/ui/text-area";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cancelWarning, recordCouncil, respondToWarning, type MemberWarning } from "./api";
import { personName } from "./discipline-page";
import { disciplineKeys, refreshDiscipline, useWarning } from "./queries";
import { WarningMarks } from "./warning-marks";

/** A warning: what it is about, the member's version, the council of a second one, its cancellation. */
export function WarningView() {
  const t = useTranslations("Discipline");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const { id } = useParams<{ id: string }>();
  const warning = useWarning(Number(id));

  if (warning.isError) {
    return (
      <PageShell className="max-w-4xl">
        <Alert tone="error">{errorText(warning.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!warning.data) {
    return (
      <PageShell className="max-w-4xl">
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      </PageShell>
    );
  }
  const data = warning.data;
  const day = (value: string) => format.dateTime(new Date(value), { dateStyle: "medium", numberingSystem: "latn" });
  return (
    <PageShell className="max-w-4xl">
      <BackLink href="/discipline">{t("back")}</BackLink>
      <section className="overflow-hidden rounded-lg border border-line bg-surface shadow-card">
        <div className="space-y-4 border-b border-line p-4 sm:p-6">
          <div className="flex items-start gap-4">
            <WarningMarks level={data.level} cancelled={data.status === "cancelled"} />
            <div className="min-w-0 space-y-1.5">
              <h1 className="font-display text-3xl leading-none font-bold break-words text-navy">
                <bdi>{personName(data.member)}</bdi>
              </h1>
              <p className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm text-ink">
                <span className="font-semibold">{t("warningNumber", { level: String(data.level) })}</span>
                <span>{t(`ground.${data.ground}`)}</span>
                {data.status === "cancelled" ? <Badge tone="neutral">{t("cancelled")}</Badge> : null}
              </p>
              <p className="text-sm text-muted">
                {t("givenBy", { name: personName(data.issued_by), date: day(data.issued_at) })}
              </p>
            </div>
          </div>
          {data.status === "cancelled" ? (
            <Alert tone="info">
              {t("cancelledBy", { name: personName(data.cancelled_by), reason: data.cancel_reason })}
            </Alert>
          ) : null}
        </div>
        <dl className="divide-y divide-line">
          {data.rule ? <Item term={t("detailRule")} value={data.rule} /> : null}
          <Item term={t("detailFacts")} value={data.facts} />
          {data.expected ? <Item term={t("detailExpected")} value={data.expected} /> : null}
          {data.project ? <Item term={t("detailProject")} value={data.project.name} /> : null}
        </dl>
      </section>
      <Card title={t("responseTitle")}>
        {data.permissions.respond ? (
          <ResponseForm warning={data} />
        ) : data.member_response ? (
          <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
            {data.member_response}
          </p>
        ) : (
          <p className="text-sm text-muted">{t("noResponse")}</p>
        )}
      </Card>
      {data.council ? (
        <Card title={t("councilTitle")}>
          <div className="space-y-4">
            <p className="flex flex-wrap items-center gap-2 text-sm text-ink">
              <CalendarDays className="size-4 text-muted" aria-hidden="true" />
              {t("councilSession", {
                date: format.dateTime(new Date(data.council.starts_at), {
                  dateStyle: "medium",
                  timeStyle: "short",
                  numberingSystem: "latn",
                }),
              })}
              <Link
                href={`/meetings/${data.council.id}`}
                className="font-semibold text-navy underline-offset-2 hover:text-racing hover:underline"
              >
                {t("openSession")}
              </Link>
            </p>
            {data.permissions.record_council ? (
              <DecisionForm warning={data} />
            ) : (
              <div className="space-y-1">
                <p className="text-sm font-semibold text-ink">{t("councilDecision")}</p>
                <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
                  {data.council_decision || t("noDecision")}
                </p>
              </div>
            )}
          </div>
        </Card>
      ) : null}
      {data.permissions.cancel ? <CancelForm warning={data} /> : null}
    </PageShell>
  );
}

function Item({ term, value }: { term: string; value: string }) {
  return (
    <div className="grid gap-x-6 gap-y-1 px-4 py-3.5 sm:grid-cols-[11rem_minmax(0,1fr)] sm:px-6">
      <dt className="text-sm font-semibold text-muted">{term}</dt>
      <dd dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
        {value}
      </dd>
    </div>
  );
}

/** A text saved on the warning: the member's response, or the council's decision. */
function TextForm({
  warning,
  label,
  initial,
  submit,
  save,
}: {
  warning: MemberWarning;
  label: string;
  initial: string;
  submit: string;
  save: (text: string) => Promise<MemberWarning>;
}) {
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [text, setText] = useState(initial);
  const mutation = useMutation({
    mutationFn: () => save(text.trim()),
    onSuccess: async (saved) => {
      queryClient.setQueryData(disciplineKeys.warning(warning.id), saved);
      await refreshDiscipline(queryClient);
    },
  });
  return (
    <form
      className="space-y-3"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        mutation.mutate();
      }}
    >
      {mutation.isError ? <Alert tone="error">{errorText(mutation.error, tErrors)}</Alert> : null}
      <TextArea label={label} value={text} onChange={(event) => setText(event.target.value)} />
      <Button type="submit" size="sm" disabled={!text.trim()} loading={mutation.isPending}>
        {submit}
      </Button>
    </form>
  );
}

function ResponseForm({ warning }: { warning: MemberWarning }) {
  const t = useTranslations("Discipline");
  return (
    <TextForm
      warning={warning}
      label={t("responseLabel")}
      initial={warning.member_response}
      submit={t("saveResponse")}
      save={(text) => respondToWarning(warning.id, text)}
    />
  );
}

function DecisionForm({ warning }: { warning: MemberWarning }) {
  const t = useTranslations("Discipline");
  return (
    <TextForm
      warning={warning}
      label={t("decisionLabel")}
      initial={warning.council_decision}
      submit={t("saveDecision")}
      save={(text) => recordCouncil(warning.id, text)}
    />
  );
}

function CancelForm({ warning }: { warning: MemberWarning }) {
  const t = useTranslations("Discipline");
  const [open, setOpen] = useState(false);
  if (!open) {
    return (
      <Button variant="ghost" onClick={() => setOpen(true)}>
        {t("cancelWarning")}
      </Button>
    );
  }
  return (
    <Card>
      <TextForm
        warning={warning}
        label={t("cancelReason")}
        initial=""
        submit={t("confirmCancel")}
        save={(text) => cancelWarning(warning.id, text)}
      />
    </Card>
  );
}
