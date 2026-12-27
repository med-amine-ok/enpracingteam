"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNow, useTranslations } from "next-intl";
import { useParams, useSearchParams } from "next/navigation";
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
import { errorText } from "@/lib/error-text";
import { saveAssessment, type Assessment, type MemberMonth } from "./api";
import { ContributionList } from "./contributions";
import { rankingKeys, refreshRanking, useMemberMonth } from "./queries";
import {
  CountedWork,
  RankingGate,
  RankingNotFound,
  ScorePanel,
  isRankingNotFound,
  monthKey,
  useMonthName,
} from "./ranking-parts";

const MARKS = ["0", "1", "2", "3", "4", "5"];

/** A member's month: strictly gated under Option B confidentiality. */
export function MemberRanking() {
  return (
    <RankingGate>
      <MemberRankingContent />
    </RankingGate>
  );
}

function MemberRankingContent() {
  const t = useTranslations("Ranking");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const { id } = useParams<{ id: string }>();
  const search = useSearchParams();
  const now = useNow();
  const month = search.get("month") || monthKey(now);
  const data = useMemberMonth(Number(id), month);
  const monthName = useMonthName();

  if (data.isError) {
    if (isRankingNotFound(data.error)) {
      return <RankingNotFound />;
    }
    return (
      <PageShell>
        <Alert tone="error">{errorText(data.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!data.data) {
    return (
      <PageShell>
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </PageShell>
    );
  }
  const memberMonth = data.data;
  const name = `${memberMonth.member.first_name} ${memberMonth.member.last_name}`;
  return (
    <PageShell>
      <BackLink href="/ranking/team">{t("backToTeam")}</BackLink>
      <PageHeader
        eyebrow={tShell("groups.team")}
        title={<bdi>{name}</bdi>}
        // The department's name is in English: kept whole inside an Arabic line.
        description={memberMonth.department ? `\u2068${memberMonth.department.name}\u2069` : undefined}
      />
      <ScorePanel score={memberMonth.score} month={monthName(memberMonth.month)} />
      {memberMonth.permissions.assess ? (
        <Card title={t("assessTitle")} description={t("assessIntro")}>
          {memberMonth.published ? (
            <div className="mb-4">
              <Alert tone="info">{t("publishedAssessment")}</Alert>
            </div>
          ) : null}
          <AssessmentForm memberMonth={memberMonth} />
        </Card>
      ) : null}
      <div className="grid items-start gap-5 xl:grid-cols-2">
        <div className="space-y-5">
          <CountedWork score={memberMonth.score} />
        </div>
        <Card flush title={t("contributionsTitle")}>
          <ContributionList contributions={memberMonth.contributions} empty={t("noContributions")} />
        </Card>
      </div>
    </PageShell>
  );
}

/** "" (not marked), "na" (with a reason), or the mark. */
function criterionValue(mark: number | null | undefined, reason?: string) {
  if (mark != null) {
    return String(mark);
  }
  return reason ? "na" : "";
}

function AssessmentForm({ memberMonth }: { memberMonth: MemberMonth }) {
  const t = useTranslations("Ranking");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const initial: Partial<Assessment> = memberMonth.assessment ?? {};
  const [communication, setCommunication] = useState(criterionValue(initial.communication_mark));
  const [workshop, setWorkshop] = useState(criterionValue(initial.workshop_mark, initial.workshop_na_reason));
  const [workshopReason, setWorkshopReason] = useState(initial.workshop_na_reason ?? "");
  const [events, setEvents] = useState(criterionValue(initial.events_mark, initial.events_na_reason));
  const [eventsReason, setEventsReason] = useState(initial.events_na_reason ?? "");
  const [logistics, setLogistics] = useState(criterionValue(initial.logistics_mark));
  const [effort, setEffort] = useState(criterionValue(initial.effort_mark));
  const [evidence, setEvidence] = useState(initial.effort_evidence ?? "");
  const [excused, setExcused] = useState(initial.excused_weeks ? String(Number(initial.excused_weeks)) : "0");
  const [noWork, setNoWork] = useState(initial.no_work_available ?? false);
  const [note, setNote] = useState(initial.note ?? "");
  const markOf = (value: string) => (value === "" || value === "na" ? null : Number(value));

  const save = useMutation({
    mutationFn: () =>
      saveAssessment(memberMonth.member.id, {
        month: memberMonth.month,
        communication_mark: markOf(communication),
        workshop_mark: markOf(workshop),
        workshop_na_reason: workshop === "na" ? workshopReason.trim() : "",
        events_mark: markOf(events),
        events_na_reason: events === "na" ? eventsReason.trim() : "",
        logistics_mark: markOf(logistics),
        effort_mark: markOf(effort),
        effort_evidence: evidence,
        excused_weeks: excused || "0",
        no_work_available: noWork,
        note,
      }),
    onSuccess: async (saved) => {
      queryClient.setQueryData(rankingKeys.member(saved.member.id, saved.month), saved);
      await refreshRanking(queryClient);
    },
  });
  const missingReason = (workshop === "na" && !workshopReason.trim()) || (events === "na" && !eventsReason.trim());

  const markSelect = (label: string, value: string, onChange: (value: string) => void, na = false) => (
    <SelectField label={label} value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{t("markNone")}</option>
      {na ? <option value="na">{t("markNa")}</option> : null}
      {MARKS.map((mark) => (
        <option key={mark} value={mark}>
          {mark}/5
        </option>
      ))}
    </SelectField>
  );

  return (
    <form
      className="space-y-5"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (!missingReason) {
          save.mutate();
        }
      }}
    >
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      {save.isSuccess ? <Alert tone="success">{t("saved")}</Alert> : null}
      <div className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {markSelect(t("communicationLabel"), communication, setCommunication)}
        <div className="space-y-2">
          {markSelect(t("workshopLabel"), workshop, setWorkshop, true)}
          {workshop === "na" ? (
            <TextField
              label={`${t("naReasonLabel")} (${t("workshop")})`}
              required
              value={workshopReason}
              onChange={(event) => setWorkshopReason(event.target.value)}
            />
          ) : null}
        </div>
        <div className="space-y-2">
          {markSelect(t("eventsLabel"), events, setEvents, true)}
          {events === "na" ? (
            <TextField
              label={`${t("naReasonLabel")} (${t("events")})`}
              required
              value={eventsReason}
              onChange={(event) => setEventsReason(event.target.value)}
            />
          ) : null}
        </div>
        {markSelect(t("logisticsLabel"), logistics, setLogistics)}
        {markSelect(t("effortLabel"), effort, setEffort)}
        <TextField
          label={t("excusedWeeksLabel")}
          type="number"
          min={0}
          max={5}
          step="0.5"
          value={excused}
          onChange={(event) => setExcused(event.target.value)}
        />
      </div>
      <TextArea
        label={t("effortEvidenceLabel")}
        rows={2}
        value={evidence}
        onChange={(event) => setEvidence(event.target.value)}
      />
      <label className="flex items-start gap-2.5 text-sm text-ink">
        <input
          type="checkbox"
          className="mt-0.5 size-4 shrink-0 accent-navy"
          checked={noWork}
          onChange={(event) => setNoWork(event.target.checked)}
        />
        {t("noWorkLabel")}
      </label>
      <TextArea label={t("noteLabel")} rows={2} value={note} onChange={(event) => setNote(event.target.value)} />
      {memberMonth.assessment?.assessed_by ? (
        <p className="text-xs text-muted">
          {t("assessedBy", {
            name: `${memberMonth.assessment.assessed_by.first_name} ${memberMonth.assessment.assessed_by.last_name}`,
          })}
        </p>
      ) : null}
      <Button type="submit" loading={save.isPending} disabled={missingReason}>
        {t("saveAssessment")}
      </Button>
    </form>
  );
}
