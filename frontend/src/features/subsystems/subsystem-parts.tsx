"use client";

import { Users } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Avatar } from "@/components/ui/avatar";
import type { Column } from "@/components/ui/data-table";
import { StepTrack } from "@/components/ui/step-track";
import { SubsystemStatusBadge } from "@/features/work/badges";
import { Link } from "@/i18n/navigation";
import type { MemberSummary, SubsystemStatus } from "./api";

/** What every list of subsystems knows about one of them. */
type SubsystemProgress = {
  id: number;
  name: string;
  code: string | null;
  status: SubsystemStatus;
  completed_steps: number;
  total_steps: number;
  progress_pct: number;
  active_members_count: number;
};

/** Above this many steps (a parent adds up those of its children), one light stands for several steps. */
const MAX_LIGHTS = 14;

/** The steps already validated, one light each, with the exact count beside them. */
export function StepsMeter({ subsystem }: { subsystem: SubsystemProgress }) {
  const t = useTranslations("Subsystems");
  const { completed_steps: done, total_steps: total, status } = subsystem;
  const lights = Math.min(total, MAX_LIGHTS);
  return (
    <span className="flex items-center gap-3">
      {total > 0 ? (
        <StepTrack
          done={total > lights ? Math.floor((done / total) * lights) : done}
          total={lights}
          current={status === "blocked" ? "blocked" : status === "active" ? "active" : "waiting"}
          label={t("stepsSummary", { done: String(done), total: String(total) })}
          className="w-32 shrink-0"
        />
      ) : null}
      <span dir="ltr" className="text-xs text-muted tabular-nums" aria-hidden={total > 0}>
        {done}/{total}
      </span>
    </span>
  );
}

/** Who works on it: their initials, and their names for screen readers and under the mouse. */
export function Engineers({ members, count }: { members?: MemberSummary[]; count: number }) {
  const t = useTranslations("Subsystems");
  const label = t("membersCount", { count, shown: String(count) });
  if (!members?.length) {
    return (
      <span className="inline-flex items-center gap-1.5 text-sm whitespace-nowrap text-muted">
        <Users className="size-4" aria-hidden="true" />
        <span aria-hidden="true">{count}</span>
        <span className="sr-only">{label}</span>
      </span>
    );
  }
  const shown = members.length > 4 ? members.slice(0, 3) : members;
  const names = members.map((member) => `${member.first_name} ${member.last_name}`).join(", ");
  return (
    <span className="relative inline-flex items-center" title={names}>
      <span className="sr-only">{names}</span>
      {shown.map((member) => (
        <Avatar
          key={member.id}
          firstName={member.first_name}
          lastName={member.last_name}
          seed={member.id}
          size="sm"
          className="-ms-1.5 ring-2 ring-surface first-of-type:ms-0"
        />
      ))}
      {members.length > shown.length ? (
        <span className="ms-1.5 text-xs font-semibold text-muted" aria-hidden="true">
          +{members.length - shown.length}
        </span>
      ) : null}
    </span>
  );
}

/** The name of a subsystem, which opens it from anywhere on its row, then its code and what else there is to say. */
export function SubsystemName({
  subsystem,
  parent,
  facts = [],
  heading: Heading = "h2",
}: {
  subsystem: { id: number; name: string; code: string | null };
  /** The name of its parent, only for screen readers: the eye sees it in the tree. */
  parent?: string;
  facts?: ReactNode[];
  heading?: "h2" | "h3";
}) {
  const t = useTranslations("Subsystems");
  const said = [
    subsystem.code ? (
      <bdi key="code" className="font-mono">
        {subsystem.code}
      </bdi>
    ) : null,
    ...facts,
  ].filter(Boolean);
  return (
    <div className="min-w-0 leading-snug">
      <Heading>
        <Link
          href={`/subsystems/${subsystem.id}`}
          dir="auto"
          className="font-semibold break-words text-navy after:absolute after:inset-0 hover:text-racing"
        >
          {subsystem.name}
        </Link>
      </Heading>
      {parent ? (
        <span className="sr-only">
          {t("parentLabel")} : {parent}
        </span>
      ) : null}
      {said.length > 0 ? (
        <p className="mt-0.5 text-xs break-words text-muted">
          {said.map((fact, index) => (
            <span key={index}>
              {index > 0 ? " · " : null}
              {fact}
            </span>
          ))}
        </p>
      ) : null}
    </div>
  );
}

/** The columns every list of subsystems ends with. `membersOf`: their names, where the list has them. */
export function useProgressColumns<Row extends SubsystemProgress>(
  membersOf?: (row: Row) => MemberSummary[],
): Column<Row>[] {
  const t = useTranslations("Subsystems");
  return [
    { key: "status", header: t("fieldStatus"), cell: (row) => <SubsystemStatusBadge status={row.status} /> },
    { key: "steps", header: t("columns.steps"), cell: (row) => <StepsMeter subsystem={row} /> },
    {
      key: "progress",
      header: t("columns.progress"),
      numeric: true,
      cell: (row) => `${Math.round(row.progress_pct)}%`,
    },
    {
      key: "engineers",
      header: t("columns.engineers"),
      cell: (row) => <Engineers members={membersOf?.(row)} count={row.active_members_count} />,
    },
  ];
}
