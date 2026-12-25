"use client";

import { OctagonAlert, UserMinus, UserPlus } from "lucide-react";
import { useNow, useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useMembers } from "@/features/members/use-members";
import { clubToday } from "@/lib/dates";
import { BlockerStatusBadge, ImpactBadge, SeverityBadge } from "../badges";
import {
  BLOCKER_IMPACTS,
  BLOCKER_ORIGINS,
  BLOCKER_SEVERITIES,
  INVOLVEMENT_ROLES,
  addBlockerInvolvement,
  removeBlockerInvolvement,
  reportBlocker,
  type Blocker,
  type BlockerImpact,
  type BlockerInvolvementRole,
  type BlockerOrigin,
  type BlockerSeverity,
  type DeliverableDetail,
} from "../api";
import { endName } from "./dependencies";
import { ConfirmDialog, MutationError, TextArea, memberName, useDates, useWorkMutation } from "./shared";

/** The actual obstacles on this Deliverable (guide §10): they never change its workflow status. */
export function Blockers({ deliverable }: { deliverable: DeliverableDetail }) {
  const t = useTranslations("Deliverables");
  const [reporting, setReporting] = useState(false);
  const blockers = [...deliverable.blockers].sort((a, b) => b.reported_at.localeCompare(a.reported_at));
  return (
    <Card
      title={t("blockersTitle")}
      action={
        deliverable.rights.report_blocker ? (
          <Button variant="secondary" size="sm" onClick={() => setReporting(true)}>
            <OctagonAlert className="size-4" aria-hidden="true" />
            {t("blockerReport")}
          </Button>
        ) : null
      }
    >
      {blockers.length === 0 ? <p className="text-sm text-muted">{t("blockersNone")}</p> : null}
      <ul className="space-y-3">
        {blockers.map((blocker) => (
          <BlockerItem key={blocker.id} deliverable={deliverable} blocker={blocker} />
        ))}
      </ul>
      {reporting ? <ReportBlocker deliverable={deliverable} onClose={() => setReporting(false)} /> : null}
    </Card>
  );
}

function BlockerItem({ deliverable, blocker }: { deliverable: DeliverableDetail; blocker: Blocker }) {
  const t = useTranslations("Deliverables");
  const tWorkflow = useTranslations("Workflow");
  const { day, moment } = useDates();
  const [addingMember, setAddingMember] = useState(false);
  const milestone = deliverable.milestones.find((item) => item.id === blocker.milestone);
  const link = deliverable.dependencies.prerequisites.find((item) => item.id === blocker.dependency_link);
  const removeInv = useWorkMutation((memberId: number) => removeBlockerInvolvement(blocker.id, memberId));
  const involvements = blocker.involvements ?? [];
  const resolutionNote = blocker.resolution?.resolution_note || blocker.resolution_note;
  return (
    <li className="space-y-2 rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center gap-2">
        <SeverityBadge severity={blocker.severity} />
        {blocker.status ? <BlockerStatusBadge status={blocker.status} /> : null}
        {blocker.impact ? <ImpactBadge impact={blocker.impact} /> : null}
        {blocker.origin ? <Badge tone="neutral">{tWorkflow(`origin.${blocker.origin}`)}</Badge> : null}
      </div>
      <p dir="auto" className="text-sm whitespace-pre-line text-ink">
        {blocker.description}
      </p>
      {blocker.required_action ? (
        <p dir="auto" className="text-xs text-muted">
          {t("pair", { label: t("requiredAction"), value: blocker.required_action })}
        </p>
      ) : null}
      {milestone ? (
        <p className="text-xs text-muted">{t("pair", { label: t("contextMilestone"), value: milestone.title })}</p>
      ) : null}
      {link ? (
        <p className="text-xs text-muted">
          {t("pair", { label: t("relatedDependency"), value: endName(link.prerequisite) })}
        </p>
      ) : null}
      <p className="text-xs text-muted">
        {t("reportedBy", { name: memberName(blocker.reported_by) || t("someone"), date: moment(blocker.reported_at) })}
        {blocker.responsible_unit ? ` · ${blocker.responsible_unit.name}` : ""}
      </p>
      {blocker.known_since ? (
        <p className="text-xs text-muted">{t("pair", { label: t("knownSince"), value: day(blocker.known_since) })}</p>
      ) : null}
      {blocker.validation?.relief_approved ? (
        <p className="text-xs text-ink">
          <Badge tone="info">{t("blockerReliefApproved", { days: blocker.validation.relief_days })}</Badge>
        </p>
      ) : null}
      {blocker.resolution ? (
        <p className="text-xs text-muted">
          {t("blockerResolvedBy", {
            name: memberName(blocker.resolution.resolved_by) || t("someone"),
            date: moment(blocker.resolution.resolved_at),
          })}
        </p>
      ) : null}
      {resolutionNote ? (
        <p dir="auto" className="text-xs text-ink italic">
          {resolutionNote}
        </p>
      ) : null}
      {involvements.length > 0 || blocker.rights.manage_involvement ? (
        <div className="space-y-1.5 border-t border-line/60 pt-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-2xs font-semibold tracking-wider text-muted uppercase">
              {t("blockerInvolvements")}
            </span>
            {blocker.rights.manage_involvement && !addingMember ? (
              <Button variant="ghost" size="sm" onClick={() => setAddingMember(true)}>
                <UserPlus className="size-3.5" aria-hidden="true" />
                {t("addInvolvement")}
              </Button>
            ) : null}
          </div>
          {involvements.length > 0 ? (
            <ul className="space-y-1 text-xs">
              {involvements.map((inv) => (
                <li key={inv.id} className="flex flex-wrap items-center gap-1.5">
                  <span className="font-medium text-ink">
                    <bdi>{memberName(inv.member)}</bdi>
                  </span>
                  {inv.involvement_role ? (
                    <Badge tone="neutral">{tWorkflow(`involvementRole.${inv.involvement_role}`)}</Badge>
                  ) : null}
                  {inv.note ? <span className="text-muted">· {inv.note}</span> : null}
                  {blocker.rights.manage_involvement ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`${t("removeInvolvement")} ${memberName(inv.member)}`}
                      disabled={removeInv.isPending}
                      onClick={() => removeInv.mutate(inv.member.id)}
                    >
                      <UserMinus className="size-3.5" aria-hidden="true" />
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
          <MutationError error={removeInv.error} />
          {addingMember ? (
            <AddInvolvementForm blocker={blocker} onClose={() => setAddingMember(false)} />
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

function AddInvolvementForm({ blocker, onClose }: { blocker: Blocker; onClose: () => void }) {
  const t = useTranslations("Deliverables");
  const tWorkflow = useTranslations("Workflow");
  const members = useMembers();
  const [memberId, setMemberId] = useState("");
  const [role, setRole] = useState<BlockerInvolvementRole>("resolver");
  const [note, setNote] = useState("");
  const people = useMemo(() => {
    const taken = new Set((blocker.involvements ?? []).map((inv) => inv.member.id));
    return (members.data ?? [])
      .filter((item) => item.status !== "alumni" && !taken.has(item.id))
      .sort((a, b) => memberName(a).localeCompare(memberName(b)));
  }, [members.data, blocker.involvements]);
  const save = useWorkMutation(
    () =>
      addBlockerInvolvement(blocker.id, {
        member: Number(memberId),
        involvement_role: role,
        note: note.trim(),
      }),
    onClose,
  );
  return (
    <div className="space-y-2 rounded-md border border-line bg-canvas p-2.5">
      <MutationError error={save.error} />
      <div className="grid gap-2 sm:grid-cols-2">
        <SelectField label={t("member")} value={memberId} onChange={(e) => setMemberId(e.target.value)}>
          <option value="">{t("choose")}</option>
          {people.map((person) => (
            <option key={person.id} value={person.id}>
              {memberName(person)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("involvementRole")}
          value={role}
          onChange={(e) => setRole(e.target.value as BlockerInvolvementRole)}
        >
          {INVOLVEMENT_ROLES.map((value) => (
            <option key={value} value={value}>
              {tWorkflow(`involvementRole.${value}`)}
            </option>
          ))}
        </SelectField>
      </div>
      <TextField label={t("involvementNote")} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex justify-end gap-2">
        <Button size="sm" variant="ghost" onClick={onClose} disabled={save.isPending}>
          {t("close")}
        </Button>
        <Button size="sm" disabled={!memberId} loading={save.isPending} onClick={() => save.mutate()}>
          {t("addInvolvement")}
        </Button>
      </div>
    </div>
  );
}

function ReportBlocker({ deliverable, onClose }: { deliverable: DeliverableDetail; onClose: () => void }) {
  const t = useTranslations("Deliverables");
  const tWorkflow = useTranslations("Workflow");
  const [origin, setOrigin] = useState<BlockerOrigin>("technical");
  const [severity, setSeverity] = useState<BlockerSeverity>("medium");
  const [impact, setImpact] = useState<BlockerImpact>("partial");
  const [description, setDescription] = useState("");
  const [requiredAction, setRequiredAction] = useState("");
  const [milestone, setMilestone] = useState("");
  const [link, setLink] = useState("");
  const [knownSince, setKnownSince] = useState("");
  const today = clubToday(useNow());
  const report = useWorkMutation(
    () =>
      reportBlocker({
        deliverable: deliverable.id,
        origin,
        severity,
        impact,
        description: description.trim(),
        required_action: requiredAction.trim(),
        milestone: milestone ? Number(milestone) : null,
        dependency_link: link ? Number(link) : null,
        known_since: knownSince || null,
      }),
    onClose,
  );
  const milestones = deliverable.milestones.filter((item) => !item.is_cancelled);
  const links = deliverable.dependencies.prerequisites.filter((item) => item.state !== "cancelled");
  return (
    <ConfirmDialog
      title={t("blockerReportTitle")}
      confirm={t("blockerReport")}
      pending={report.isPending}
      error={report.error}
      disabled={!description.trim()}
      onConfirm={() => report.mutate()}
      onClose={onClose}
    >
      <p className="text-xs text-muted">{t("blockerReportHint")}</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <SelectField
          label={t("origin")}
          value={origin}
          onChange={(event) => setOrigin(event.target.value as BlockerOrigin)}
        >
          {BLOCKER_ORIGINS.map((value) => (
            <option key={value} value={value}>
              {tWorkflow(`origin.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("severity")}
          value={severity}
          onChange={(event) => setSeverity(event.target.value as BlockerSeverity)}
        >
          {BLOCKER_SEVERITIES.map((value) => (
            <option key={value} value={value}>
              {tWorkflow(`severity.${value}`)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("impact")}
          value={impact}
          onChange={(event) => setImpact(event.target.value as BlockerImpact)}
        >
          {BLOCKER_IMPACTS.map((value) => (
            <option key={value} value={value}>
              {tWorkflow(`impact.${value}`)}
            </option>
          ))}
        </SelectField>
      </div>
      <TextArea label={t("blockerDescription")} value={description} onChange={setDescription} required />
      <TextArea label={t("requiredAction")} value={requiredAction} onChange={setRequiredAction} rows={2} />
      <TextField
        label={t("knownSinceOptional")}
        type="date"
        max={today}
        value={knownSince}
        onChange={(event) => setKnownSince(event.target.value)}
      />
      {milestones.length > 0 ? (
        <SelectField
          label={t("contextMilestoneOptional")}
          value={milestone}
          onChange={(event) => setMilestone(event.target.value)}
        >
          <option value="">{t("none")}</option>
          {milestones.map((item) => (
            <option key={item.id} value={item.id}>
              {item.title}
            </option>
          ))}
        </SelectField>
      ) : null}
      {links.length > 0 ? (
        <SelectField
          label={t("relatedDependencyOptional")}
          value={link}
          onChange={(event) => setLink(event.target.value)}
        >
          <option value="">{t("none")}</option>
          {links.map((item) => (
            <option key={item.id} value={item.id}>
              {endName(item.prerequisite)}
            </option>
          ))}
        </SelectField>
      ) : null}
    </ConfirmDialog>
  );
}
