"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { useFormatter, useNow, useTranslations } from "next-intl";
import { useMemo, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { useMembers } from "@/features/members/use-members";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import {
  createContribution,
  rejectContribution,
  validateContribution,
  type Contribution,
  type ContributionStatus,
} from "./api";
import { refreshRanking, useContributions } from "./queries";
import { RankingGate, RankingNotFound, RankingTabs, isRankingNotFound } from "./ranking-parts";

const STATUS_TONES: Record<ContributionStatus, BadgeTone> = {
  proposed: "warning",
  validated: "success",
  rejected: "danger",
};

/** Propose/decide contribution points: strictly gated under Option B confidentiality. */
export function ContributionsPage() {
  return (
    <RankingGate>
      <ContributionsContent />
    </RankingGate>
  );
}

function ContributionsContent() {
  const t = useTranslations("Ranking");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const points = useContributions();
  if (points.isError && isRankingNotFound(points.error)) {
    return <RankingNotFound />;
  }
  const toDecide = points.data?.filter((point) => point.permissions.decide) ?? [];
  const others = points.data?.filter((point) => !point.permissions.decide) ?? [];

  return (
    <PageShell>
      <PageHeader
        eyebrow={tShell("groups.team")}
        title={t("contributionsTitle")}
        description={t("contributionsIntro")}
      />
      <RankingTabs current="contributions" />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
        <Card title={t("proposeTitle")}>
          <ProposeForm />
        </Card>
        <div className="space-y-5">
          {points.isError ? (
            <Alert tone="error">{errorText(points.error, tErrors)}</Alert>
          ) : !points.data ? (
            <Card>
              <LinesPlaceholder lines={4} />
            </Card>
          ) : (
            <>
              {toDecide.length > 0 ? (
                <Card flush title={t("toDecideTitle")}>
                  <ContributionList contributions={toDecide} empty="" />
                </Card>
              ) : null}
              <Card flush title={t("allTitle")}>
                <ContributionList contributions={others} empty={t("noContributions")} />
              </Card>
            </>
          )}
        </div>
      </div>
    </PageShell>
  );
}

function ProposeForm() {
  const t = useTranslations("Ranking");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const me = useMe();
  const members = useMembers();
  const now = useNow();
  const today = clubToday(now);
  const [member, setMember] = useState("");
  const [count, setCount] = useState("1");
  const [description, setDescription] = useState("");
  const [day, setDay] = useState(today);
  const people = useMemo(
    () =>
      (members.data ?? [])
        .filter((person) => person.status !== "alumni" && person.id !== me.data?.id)
        .sort((a, b) => `${a.first_name} ${a.last_name}`.localeCompare(`${b.first_name} ${b.last_name}`)),
    [members.data, me.data?.id],
  );
  const save = useMutation({
    mutationFn: () =>
      createContribution({
        member_id: member ? Number(member) : me.data!.id,
        points: Number(count),
        description: description.trim(),
        occurred_on: day,
      }),
    onSuccess: async () => {
      setDescription("");
      await refreshRanking(queryClient);
    },
  });

  return (
    <form
      className="space-y-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (description.trim() && me.data) {
          save.mutate();
        }
      }}
    >
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <SelectField label={t("beneficiaryLabel")} value={member} onChange={(event) => setMember(event.target.value)}>
        <option value="">{t("myself")}</option>
        {people.map((person) => (
          <option key={person.id} value={person.id}>
            {person.first_name} {person.last_name}
          </option>
        ))}
      </SelectField>
      <SelectField label={t("pointsLabel")} value={count} onChange={(event) => setCount(event.target.value)}>
        {["1", "2", "3"].map((value) => (
          <option key={value} value={value}>
            {t(`pointsOption.${value as "1" | "2" | "3"}`)}
          </option>
        ))}
      </SelectField>
      <TextArea
        label={t("descriptionLabel")}
        required
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      <TextField
        label={t("dateLabel")}
        type="date"
        max={today}
        value={day}
        onChange={(event) => setDay(event.target.value)}
      />
      <Button type="submit" loading={save.isPending} disabled={!description.trim() || !day}>
        {t("propose")}
      </Button>
    </form>
  );
}

export function ContributionList({ contributions, empty }: { contributions: Contribution[]; empty: string }) {
  if (contributions.length === 0) {
    return empty ? <p className="px-4 py-4 text-sm text-muted sm:px-5">{empty}</p> : null;
  }
  return (
    <ul className="divide-y divide-line">
      {contributions.map((point) => (
        <ContributionRow key={point.id} point={point} />
      ))}
    </ul>
  );
}

function ContributionRow({ point }: { point: Contribution }) {
  const t = useTranslations("Ranking");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const queryClient = useQueryClient();
  const [refusing, setRefusing] = useState(false);
  const [note, setNote] = useState("");
  const decide = useMutation({
    mutationFn: (approve: boolean) => (approve ? validateContribution(point.id) : rejectContribution(point.id, note)),
    onSuccess: async () => {
      setRefusing(false);
      await refreshRanking(queryClient);
    },
  });
  const date = format.dateTime(new Date(point.occurred_on), { dateStyle: "medium", numberingSystem: "latn" });

  return (
    <li className="space-y-2 px-4 py-4 sm:px-5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1.5">
        <p className="min-w-0 flex-1 basis-56 text-sm font-semibold break-words text-navy">
          {t("contributionLine", {
            count: point.points,
            name: `${point.member.first_name} ${point.member.last_name}`,
            date,
          })}
        </p>
        <Badge tone={STATUS_TONES[point.status]}>{t(`contributionStatus.${point.status}`)}</Badge>
      </div>
      <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
        {point.description}
      </p>
      {point.proposed_by ? (
        <p className="text-xs text-muted">
          {t("proposedBy", { name: `${point.proposed_by.first_name} ${point.proposed_by.last_name}` })}
        </p>
      ) : null}
      {point.decision_note ? <Alert tone="warning">{t("decisionNote", { note: point.decision_note })}</Alert> : null}
      {decide.isError ? <Alert tone="error">{errorText(decide.error, tErrors)}</Alert> : null}
      {point.permissions.decide && !refusing ? (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => decide.mutate(true)} loading={decide.isPending}>
            <Check className="size-4" aria-hidden="true" />
            {t("validate")}
          </Button>
          <Button size="sm" variant="secondary" onClick={() => setRefusing(true)}>
            <X className="size-4" aria-hidden="true" />
            {t("reject")}
          </Button>
        </div>
      ) : null}
      {refusing ? (
        <form
          className="space-y-3 rounded-md border border-line bg-canvas p-3 sm:p-4"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            decide.mutate(false);
          }}
        >
          <TextArea label={t("rejectReason")} rows={2} value={note} onChange={(event) => setNote(event.target.value)} />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="sm" disabled={!note.trim()} loading={decide.isPending}>
              {t("rejectConfirm")}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setRefusing(false)}>
              {t("cancel")}
            </Button>
          </div>
        </form>
      ) : null}
    </li>
  );
}
