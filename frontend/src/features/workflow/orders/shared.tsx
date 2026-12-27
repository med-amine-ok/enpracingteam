"use client";

import { X } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { normalizeText } from "@/features/members/search";
import { useMembers, useOrgUnits } from "@/features/members/use-members";
import type { Member, WorkOrderStatus } from "../api";
import { TextArea, labelClass } from "../fields";
import { isProposal, proposalOutline } from "../rows";
import { Fact } from "../summary-card";

export { Fact, TextArea, isProposal, proposalOutline };

/** Once it is no longer a draft, a change of its budget or weights needs a reason (spec §7.2). */
export function isLocked(status: WorkOrderStatus | undefined) {
  return !!status && status !== "draft";
}

export function memberName(member: Pick<Member, "first_name" | "last_name"> | null | undefined) {
  return member ? `${member.first_name} ${member.last_name}`.trim() : "";
}

/** A date (or a date and time) as the reader writes it, in Latin digits even in Arabic. */
export function useDay() {
  const format = useFormatter();
  return (value: string | null | undefined, withTime = false) =>
    value
      ? format.dateTime(new Date(value), {
          dateStyle: "medium",
          ...(withTime ? { timeStyle: "short" } : {}),
          numberingSystem: "latn",
        })
      : "";
}

/** The units a Work Order may belong to: the departments and poles (not the board nor the team itself). */
const DEPARTMENT_TYPES = ["club_department", "technical_department", "club_pole"];

export function useDepartments() {
  const units = useOrgUnits();
  const departments = useMemo(
    () =>
      (units.data ?? [])
        .filter((unit) => DEPARTMENT_TYPES.includes(unit.type) && unit.is_active !== false)
        .sort((a, b) => a.name.localeCompare(b.name)),
    [units.data],
  );
  return { ...units, departments };
}

/** Members chosen among the active members, found by name. */
export function MemberPicker({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number[];
  onChange: (value: number[]) => void;
}) {
  const t = useTranslations("WorkOrders");
  const members = useMembers();
  const [query, setQuery] = useState("");
  const groupId = useId();
  const all = (members.data ?? []).filter((member) => member.status === "active" || value.includes(member.id));
  const words = normalizeText(query);
  const shown = all
    .filter((member) => !words || normalizeText(memberName(member)).includes(words) || value.includes(member.id))
    .sort((a, b) => memberName(a).localeCompare(memberName(b)))
    .slice(0, 40);
  return (
    <fieldset className="space-y-1.5">
      <legend className={labelClass} id={groupId}>
        {label}
      </legend>
      <input
        type="search"
        dir="auto"
        aria-label={t("memberSearch")}
        placeholder={t("memberSearch")}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        className="h-10 w-full rounded-md border border-line bg-surface px-3 text-sm text-ink shadow-xs transition placeholder:text-muted/70 focus:border-navy focus:ring-3 focus:ring-navy/10 focus:outline-none"
      />
      <ul className="max-h-48 space-y-1 overflow-y-auto rounded-md border border-line p-2" aria-labelledby={groupId}>
        {shown.map((member) => (
          <li key={member.id}>
            <label className="flex items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                className="size-4 accent-navy"
                checked={value.includes(member.id)}
                onChange={(event) =>
                  onChange(
                    event.target.checked ? [...value, member.id] : value.filter((chosen) => chosen !== member.id),
                  )
                }
              />
              <bdi>{memberName(member)}</bdi>
            </label>
          </li>
        ))}
        {members.data && shown.length === 0 ? <li className="text-xs text-muted">{t("noMemberFound")}</li> : null}
      </ul>
      {value.length > 0 ? <p className="text-xs text-muted">{t("membersChosen", { count: value.length })}</p> : null}
    </fieldset>
  );
}

/** A dialog above the page: Escape or the close button leave it; the focus goes inside it. */
export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const t = useTranslations("WorkOrders");
  const titleId = useId();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const first = box.current?.querySelector<HTMLElement>("textarea, input, select, button:not([data-close])");
    first?.focus();
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-navy-950/60 p-4">
      <div
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="max-h-[90vh] w-full max-w-lg space-y-4 overflow-y-auto rounded-lg bg-surface p-5 shadow-card sm:p-6"
      >
        <div className="flex items-start justify-between gap-3">
          <h2 id={titleId} className="heading text-xl leading-tight font-bold tracking-wide text-navy">
            {title}
          </h2>
          <button
            type="button"
            data-close
            onClick={onClose}
            aria-label={t("close")}
            className="rounded p-1 text-muted hover:text-ink"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
