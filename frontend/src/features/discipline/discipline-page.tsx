"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, FileWarning, Flag, ShieldCheck } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { useMe } from "@/features/auth/use-me";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  SERIOUS_GROUNDS,
  abandonExclusion,
  confirmExclusion,
  dismissReport,
  proposeExclusion,
  type BreachReport,
  type Exclusion,
  type MemberWarning,
  type SeriousGround,
} from "./api";
import { refreshDiscipline, useDisciplineRights, useExclusions, useReports, useTargets, useWarnings } from "./queries";
import { WarningMarks } from "./warning-marks";

const STEPS = [
  { rule: "first", mark: "1", line: "border-t-amber/60" },
  { rule: "second", mark: "2", line: "border-t-amber" },
  { rule: "third", mark: "3", line: "border-t-racing" },
  { rule: "immediate", mark: "28", line: "border-t-navy" },
] as const;
const GENERAL_RULES = ["authority", "grounds", "season"] as const;

/** A small form opened inside a row. */
const panelClass = "space-y-3 rounded-md border border-line bg-canvas p-3 sm:p-4";

export function personName(person: { first_name: string; last_name: string } | null | undefined) {
  return person ? `${person.first_name} ${person.last_name}` : "—";
}

/** The charter's rules, the viewer's warnings and, for who follows others, the reports, warnings and exclusions. */
export function DisciplinePage() {
  const t = useTranslations("Discipline");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const me = useMe();
  const rights = useDisciplineRights();
  const follows = Boolean(rights.data?.report || rights.data?.sees_all);
  const warnings = useWarnings();
  const reports = useReports({}, follows);
  const exclusions = useExclusions(Boolean(rights.data?.sees_all));
  const mine = warnings.data?.filter((warning) => warning.member.id === me.data?.id) ?? [];
  const others =
    warnings.data?.filter((warning) => warning.member.id !== me.data?.id && warning.season === rights.data?.season) ??
    [];

  const nothing = (text: string) => <p className="px-4 py-4 text-sm text-muted sm:px-5">{text}</p>;
  const loading = (
    <div className="p-4 sm:p-5">
      <LinesPlaceholder lines={2} />
    </div>
  );
  const failed = (error: unknown) => (
    <div className="p-4 sm:p-5">
      <Alert tone="error">{errorText(error, tErrors)}</Alert>
    </div>
  );

  const myWarnings = (
    <Card flush title={t("mineTitle")}>
      {!warnings.data ? (
        loading
      ) : mine.length === 0 ? (
        <p className="flex items-center gap-3 px-4 py-4 text-sm text-ink sm:px-5">
          <ShieldCheck className="size-5 text-muted" aria-hidden="true" />
          {t("noMine")}
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {mine.map((warning) => (
            <WarningRow key={warning.id} warning={warning} />
          ))}
        </ul>
      )}
    </Card>
  );

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.team")} title={t("title")} description={t("intro")}>
        <div className="flex flex-wrap gap-2">
          {rights.data?.report ? (
            <Link href="/discipline/report" className={buttonClassName("secondary")}>
              <Flag className="size-4" aria-hidden="true" />
              {t("report")}
            </Link>
          ) : null}
          {rights.data?.issue ? (
            <Link href="/discipline/new" className={cn(buttonClassName("primary"), "max-sm:order-first")}>
              <FileWarning className="size-4" aria-hidden="true" />
              {t("give")}
            </Link>
          ) : null}
        </div>
      </PageHeader>
      <Rules />
      {warnings.isError ? <Alert tone="error">{errorText(warnings.error, tErrors)}</Alert> : null}
      {follows ? (
        <div className="grid items-start gap-5 xl:grid-cols-2">
          <div className="space-y-5">
            {myWarnings}
            <Card flush title={t("reportsTitle")}>
              {reports.isError ? (
                failed(reports.error)
              ) : !reports.data ? (
                loading
              ) : reports.data.length === 0 ? (
                nothing(t("noReports"))
              ) : (
                <ul className="divide-y divide-line">
                  {reports.data.map((report) => (
                    <ReportRow key={report.id} report={report} />
                  ))}
                </ul>
              )}
            </Card>
          </div>
          <div className="space-y-5">
            <Card flush title={t("teamTitle")}>
              {!warnings.data ? (
                loading
              ) : others.length === 0 ? (
                nothing(t("noTeam"))
              ) : (
                <ul className="divide-y divide-line">
                  {others.map((warning) => (
                    <WarningRow key={warning.id} warning={warning} showMember />
                  ))}
                </ul>
              )}
            </Card>
            {rights.data?.sees_all ? (
              <Card flush title={t("exclusionsTitle")}>
                {exclusions.isError ? (
                  failed(exclusions.error)
                ) : !exclusions.data ? (
                  loading
                ) : exclusions.data.length === 0 ? (
                  nothing(t("noExclusions"))
                ) : (
                  <ul className="divide-y divide-line">
                    {exclusions.data.map((exclusion) => (
                      <ExclusionRow key={exclusion.id} exclusion={exclusion} />
                    ))}
                  </ul>
                )}
                <div className="border-t border-line px-4 py-3.5 sm:px-5">
                  <ProposeExclusion />
                </div>
              </Card>
            ) : null}
          </div>
        </div>
      ) : (
        myWarnings
      )}
    </PageShell>
  );
}

/** The four steps of the charter side by side, then who warns, why, and when the count starts again. */
function Rules() {
  const t = useTranslations("Discipline");
  return (
    <Card flush title={t("rulesTitle")}>
      <ol className="grid sm:grid-cols-2 xl:grid-cols-4">
        {STEPS.map(({ rule, mark, line }) => (
          <li
            key={rule}
            className={cn(
              "flex gap-3 border-t-4 px-4 py-4 sm:px-5 xl:not-first:border-s xl:not-first:border-s-line",
              line,
            )}
          >
            <span className="font-display text-3xl leading-none font-bold text-navy tabular-nums" aria-hidden="true">
              {mark}
            </span>
            <span className="text-sm text-ink">{t(`rules.${rule}`)}</span>
          </li>
        ))}
      </ol>
      <ul className="grid gap-x-8 gap-y-3 border-t border-line px-4 py-4 text-sm text-muted sm:px-5 lg:grid-cols-3">
        {GENERAL_RULES.map((rule) => (
          <li key={rule}>{t(`rules.${rule}`)}</li>
        ))}
      </ul>
    </Card>
  );
}

export function WarningRow({ warning, showMember = false }: { warning: MemberWarning; showMember?: boolean }) {
  const t = useTranslations("Discipline");
  const format = useFormatter();
  const date = format.dateTime(new Date(warning.issued_at), { dateStyle: "medium", numberingSystem: "latn" });
  return (
    <li>
      <Link
        href={`/discipline/warnings/${warning.id}`}
        className="group flex items-center gap-3.5 px-4 py-3.5 transition-colors hover:bg-canvas focus-visible:-outline-offset-2 sm:px-5"
      >
        <WarningMarks level={warning.level} cancelled={warning.status === "cancelled"} />
        <span className="min-w-0 flex-1 space-y-0.5">
          <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
            <span className="font-semibold break-words text-navy group-hover:text-racing">
              {showMember
                ? t("warningOf", { level: String(warning.level), name: personName(warning.member) })
                : t("warningNumber", { level: String(warning.level) })}
            </span>
            {warning.status === "cancelled" ? <Badge tone="neutral">{t("cancelled")}</Badge> : null}
          </span>
          <span className="block text-sm text-ink">{t(`ground.${warning.ground}`)}</span>
          <span className="block text-xs text-muted">
            {t("givenBy", { name: personName(warning.issued_by), date })}
          </span>
        </span>
        <ChevronRight className="size-4 shrink-0 text-subtle rtl:rotate-180" aria-hidden="true" />
      </Link>
    </li>
  );
}

function ReportRow({ report }: { report: BreachReport }) {
  const t = useTranslations("Discipline");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const queryClient = useQueryClient();
  const [dismissing, setDismissing] = useState(false);
  const [note, setNote] = useState("");
  const dismiss = useMutation({
    mutationFn: () => dismissReport(report.id, note.trim()),
    onSuccess: async () => {
      setDismissing(false);
      await refreshDiscipline(queryClient);
    },
  });
  const date = format.dateTime(new Date(report.created_at), { dateStyle: "medium", numberingSystem: "latn" });
  const tone = report.status === "open" ? "warning" : report.status === "warned" ? "danger" : "neutral";

  return (
    <li className="space-y-3 px-4 py-4 sm:px-5">
      <div className="flex items-start gap-3">
        <Avatar firstName={report.member.first_name} lastName={report.member.last_name} seed={report.member.id} />
        <div className="flex min-w-0 flex-1 flex-wrap items-start justify-between gap-x-4 gap-y-1.5">
          <div className="min-w-0 flex-1 basis-52 space-y-0.5">
            <p className="font-semibold break-words text-navy">
              <bdi>{personName(report.member)}</bdi>
            </p>
            <p className="text-sm text-ink">{t(`ground.${report.ground}`)}</p>
            <p className="text-xs text-muted">{t("reportedBy", { name: personName(report.reported_by), date })}</p>
          </div>
          <Badge tone={tone}>{t(`reportStatus.${report.status}`)}</Badge>
        </div>
      </div>
      <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
        {report.facts}
      </p>
      {report.handling_note ? <Alert tone="info">{t("motive", { note: report.handling_note })}</Alert> : null}
      {dismiss.isError ? <Alert tone="error">{errorText(dismiss.error, tErrors)}</Alert> : null}
      {report.permissions.handle && !dismissing ? (
        <div className="flex flex-wrap gap-2">
          <Link
            href={`/discipline/new?member=${report.member.id}&report=${report.id}`}
            className={buttonClassName("primary", "sm")}
          >
            {t("handle")}
          </Link>
          <Button size="sm" variant="secondary" onClick={() => setDismissing(true)}>
            {t("dismiss")}
          </Button>
        </div>
      ) : null}
      {dismissing ? (
        <form
          className={panelClass}
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            dismiss.mutate();
          }}
        >
          <TextArea
            label={t("dismissReason")}
            rows={2}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="sm" disabled={!note.trim()} loading={dismiss.isPending}>
              {t("confirmDismiss")}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setDismissing(false)}>
              {t("cancel")}
            </Button>
          </div>
        </form>
      ) : null}
    </li>
  );
}

function ExclusionRow({ exclusion }: { exclusion: Exclusion }) {
  const t = useTranslations("Discipline");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const queryClient = useQueryClient();
  const [step, setStep] = useState<"confirm" | "abandon" | null>(null);
  const [note, setNote] = useState("");
  const decide = useMutation({
    mutationFn: (confirm: boolean) =>
      confirm ? confirmExclusion(exclusion.id) : abandonExclusion(exclusion.id, note.trim()),
    onSuccess: async () => {
      setStep(null);
      await refreshDiscipline(queryClient);
    },
  });
  const date = format.dateTime(new Date(exclusion.proposed_at), { dateStyle: "medium", numberingSystem: "latn" });
  const name = personName(exclusion.member);
  const tone = exclusion.status === "pending" ? "warning" : exclusion.status === "confirmed" ? "danger" : "neutral";

  return (
    <li className="space-y-3 px-4 py-4 sm:px-5">
      <div className="flex items-start gap-3">
        <Avatar
          firstName={exclusion.member.first_name}
          lastName={exclusion.member.last_name}
          seed={exclusion.member.id}
        />
        <div className="flex min-w-0 flex-1 flex-wrap items-start justify-between gap-x-4 gap-y-1.5">
          <div className="min-w-0 flex-1 basis-52 space-y-0.5">
            <p className="font-semibold break-words text-navy">
              <bdi>{name}</bdi>
            </p>
            <p className="text-sm text-ink">{t(`cause.${exclusion.cause}`)}</p>
            {exclusion.serious_ground ? (
              <p className="text-sm text-ink">{t(`serious.${exclusion.serious_ground}`)}</p>
            ) : null}
            <p className="text-xs text-muted">{t("proposedBy", { name: personName(exclusion.proposed_by), date })}</p>
          </div>
          <Badge tone={tone}>{t(`exclusionStatus.${exclusion.status}`)}</Badge>
        </div>
      </div>
      {exclusion.facts ? (
        <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
          {exclusion.facts}
        </p>
      ) : null}
      {exclusion.decision_note ? <Alert tone="info">{t("motive", { note: exclusion.decision_note })}</Alert> : null}
      {decide.isError ? <Alert tone="error">{errorText(decide.error, tErrors)}</Alert> : null}
      {exclusion.permissions.decide && step === null ? (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => setStep("confirm")}>
            {t("confirmExclusion")}
          </Button>
          <Button size="sm" variant="secondary" onClick={() => setStep("abandon")}>
            {t("abandon")}
          </Button>
        </div>
      ) : null}
      {step === "confirm" ? (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-racing/30 bg-racing-soft p-3">
          <p className="text-sm text-ink">{t("confirmExclusionWarning", { name })}</p>
          <Button size="sm" onClick={() => decide.mutate(true)} loading={decide.isPending}>
            {t("yesExclude")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setStep(null)}>
            {t("cancel")}
          </Button>
        </div>
      ) : null}
      {step === "abandon" ? (
        <form
          className={panelClass}
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            decide.mutate(false);
          }}
        >
          <TextArea
            label={t("abandonReason")}
            rows={2}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="sm" disabled={!note.trim()} loading={decide.isPending}>
              {t("confirmAbandon")}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setStep(null)}>
              {t("cancel")}
            </Button>
          </div>
        </form>
      ) : null}
    </li>
  );
}

/** Art. 28: an immediate exclusion, proposed by the Bureau, then confirmed. */
function ProposeExclusion() {
  const t = useTranslations("Discipline");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const targets = useTargets();
  const [open, setOpen] = useState(false);
  const [member, setMember] = useState("");
  const [ground, setGround] = useState<SeriousGround>("violence");
  const [facts, setFacts] = useState("");
  const propose = useMutation({
    mutationFn: () => proposeExclusion({ member_id: Number(member), serious_ground: ground, facts: facts.trim() }),
    onSuccess: async () => {
      setOpen(false);
      setMember("");
      setFacts("");
      await refreshDiscipline(queryClient);
    },
  });

  if (!open) {
    return (
      <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
        {t("propose")}
      </Button>
    );
  }
  return (
    <form
      className={panelClass}
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (member && facts.trim()) {
          propose.mutate();
        }
      }}
    >
      {propose.isError ? <Alert tone="error">{errorText(propose.error, tErrors)}</Alert> : null}
      <SelectField label={t("memberLabel")} value={member} onChange={(event) => setMember(event.target.value)}>
        <option value="">{t("chooseMember")}</option>
        {(targets.data ?? []).map((target) => (
          <option key={target.id} value={target.id}>
            {personName(target)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("seriousLabel")}
        value={ground}
        onChange={(event) => setGround(event.target.value as SeriousGround)}
      >
        {SERIOUS_GROUNDS.map((value) => (
          <option key={value} value={value}>
            {t(`serious.${value}`)}
          </option>
        ))}
      </SelectField>
      <TextArea label={t("factsLabel")} value={facts} onChange={(event) => setFacts(event.target.value)} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={!member || !facts.trim()} loading={propose.isPending}>
          {t("sendProposal")}
        </Button>
        <Button variant="ghost" size="sm" onClick={() => setOpen(false)}>
          {t("cancel")}
        </Button>
      </div>
    </form>
  );
}
