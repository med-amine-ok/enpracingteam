"use client";

import { Lock, MailCheck, Trash2, UserPlus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { Member, RoleType } from "@/features/members/api";
import { clubToday } from "@/lib/dates";
import type { WizardBootstrap, WizardCheckEmailsResponse } from "../wizard-api";
import { usePendingInput } from "./pending-input";
import {
  addMemberWithHeldRoles,
  departmentHasHead,
  getDepartmentActiveRoster,
  giveDepartmentRole,
  removeFromDepartment,
  replaceInviteWithMember,
  rolesOfDepartment,
  type ParticipatingDeptOption,
  type UnifiedSubsystemOption,
} from "./wizard-state";
import {
  nextTempId,
  type MemberRef,
  type MembersAssignmentsState,
  type RoleRef,
  type WizardState,
} from "./wizard-types";

type StepPartTeamProps = {
  state: WizardState;
  bootstrap: WizardBootstrap;
  allMembers: Member[];
  canNameManager: boolean;
  participatingDepts: ParticipatingDeptOption[];
  allSubsystems: UnifiedSubsystemOption[];
  emailCheck: WizardCheckEmailsResponse | null;
  checkingEmails: boolean;
  onCheckEmails: (emails: string[]) => void;
  onChange: (next: MembersAssignmentsState) => void;
};

type RoleChoice = { ref: RoleRef; name: string; role_type: RoleType };
type Person = { ref: MemberRef; name: string };

function parseRef(value: string): number | string | null {
  if (!value) return null;
  return /^\d+$/.test(value) ? Number(value) : value;
}

/**
 * The people of a Part, department by department. The head and the admins of an existing department come with it;
 * its members are ticked and keep their role. A new department needs its own head and members.
 */
export function StepPartTeam({
  state,
  bootstrap,
  allMembers,
  canNameManager,
  participatingDepts,
  allSubsystems,
  emailCheck,
  checkingEmails,
  onCheckEmails,
  onChange,
}: StepPartTeamProps) {
  const tW = useTranslations("Projects.wizard");
  const ma = state.members_assignments;
  const people: Person[] = [
    ...allMembers
      .filter((m) => m.status !== "alumni")
      .map((m) => ({ ref: m.id, name: `${m.first_name} ${m.last_name}` }))
      .sort((a, b) => a.name.localeCompare(b.name)),
    ...ma.new_members.map((m) => ({ ref: m.temp_id, name: `${m.first_name} ${m.last_name}` })),
  ];

  return (
    <div className="space-y-6">
      {canNameManager ? (
        <div className="max-w-md">
          <SelectField
            label={tW("mandatoryPm")}
            value={ma.project_manager_ref != null ? String(ma.project_manager_ref) : ""}
            onChange={(e) =>
              onChange({ ...ma, project_manager_ref: parseRef(e.target.value), project_manager_role_ref: null })
            }
          >
            <option value="">{tW("choosePm")}</option>
            {people.map((p) => (
              <option key={String(p.ref)} value={String(p.ref)}>
                {p.name}
              </option>
            ))}
          </SelectField>
        </div>
      ) : null}

      {participatingDepts.length === 0 ? <Alert tone="info">{tW("partNeedsDepartments")}</Alert> : null}
      {participatingDepts.map((dept) => (
        <DepartmentTeam
          key={String(dept.ref)}
          dept={dept}
          ma={ma}
          state={state}
          bootstrap={bootstrap}
          allMembers={allMembers}
          people={people}
          subsystems={allSubsystems.filter((s) => String(s.org_unit_ref) === String(dept.ref))}
          onChange={onChange}
        />
      ))}

      <Invitations
        ma={ma}
        bootstrap={bootstrap}
        allMembers={allMembers}
        participatingDepts={participatingDepts}
        emailCheck={emailCheck}
        checkingEmails={checkingEmails}
        onCheckEmails={onCheckEmails}
        onChange={onChange}
      />
    </div>
  );
}

function DepartmentTeam({
  dept,
  ma,
  state,
  bootstrap,
  allMembers,
  people,
  subsystems,
  onChange,
}: {
  dept: ParticipatingDeptOption;
  ma: MembersAssignmentsState;
  state: WizardState;
  bootstrap: WizardBootstrap;
  allMembers: Member[];
  people: Person[];
  subsystems: UnifiedSubsystemOption[];
  onChange: (next: MembersAssignmentsState) => void;
}) {
  const tW = useTranslations("Projects.wizard");
  const tMem = useTranslations("Member");
  const [personRef, setPersonRef] = useState("");
  const [roleRef, setRoleRef] = useState("");
  const [level, setLevel] = useState<"main" | "junior">("main");

  const roster =
    typeof dept.ref === "number"
      ? getDepartmentActiveRoster(
          dept.ref,
          bootstrap,
          allMembers.filter((m) => m.status !== "alumni"),
          clubToday(new Date()),
        )
      : [];
  const leaders = roster.filter((r) => r.role_type !== "member");
  const leaderIds = new Set(leaders.map((r) => r.member_id));
  const members = roster.filter((r) => r.role_type === "member" && !leaderIds.has(r.member_id));
  const heldIds = new Set(roster.map((r) => r.member_id));
  const rows = ma.org_memberships.filter((row) => String(row.org_unit_ref) === String(dept.ref));
  const added = rows.filter((row) => !(typeof row.member_ref === "number" && heldIds.has(row.member_ref)));
  const nameOf = new Map(people.map((p) => [String(p.ref), p.name]));

  const newRoles = state.roles.new_roles.filter((r) => String(r.org_unit_ref) === String(dept.ref));
  const roleInfo = new Map<string, { name: string; role_type: RoleType }>([
    ...bootstrap.roles.map((r) => [String(r.id), r] as const),
    ...newRoles.map((r) => [r.temp_id, r] as const),
  ]);
  const hasHead =
    departmentHasHead(dept, bootstrap) ||
    rows.some((row) => roleInfo.get(String(row.role_ref))?.role_type === "head_of_department");
  const hasMember = rows.some((row) => roleInfo.get(String(row.role_ref))?.role_type === "member");
  const choices = roleChoices(dept, bootstrap, newRoles).filter(
    (r) => r.role_type === "member" || (dept.is_new && r.role_type === "admin") || !hasHead,
  );
  const role = choices.find((r) => String(r.ref) === roleRef);
  const inDepartment = new Set([...heldIds, ...rows.map((row) => row.member_ref)].map(String));
  const candidates = people.filter((p) => !inDepartment.has(String(p.ref)));
  const personFree = candidates.some((p) => String(p.ref) === personRef);
  usePendingInput(personFree ? (nameOf.get(personRef) ?? "") : "");

  const isTicked = (memberId: number) => rows.some((row) => row.member_ref === memberId);
  const tick = (from: MembersAssignmentsState, entry: (typeof members)[number]) =>
    giveDepartmentRole(from, {
      member_ref: entry.member_id,
      org_unit_ref: dept.ref,
      role_ref: entry.role_id,
      member_level: entry.member_level,
    });

  function addPerson() {
    const ref = parseRef(personRef);
    if (ref == null || !role || !personFree) return;
    onChange(
      giveDepartmentRole(ma, {
        member_ref: ref,
        org_unit_ref: dept.ref,
        role_ref: role.ref,
        member_level: role.role_type === "member" ? level : null,
      }),
    );
    setPersonRef("");
    setRoleRef("");
  }

  const chips = (memberRef: MemberRef, memberLevel: "main" | "junior" | null | undefined, name: string) =>
    subsystems.length > 0 ? (
      <div className="flex w-full flex-wrap gap-1.5 ps-6" role="group" aria-label={tW("subsystemsOf", { name })}>
        {subsystems.map((sub) => {
          const on = ma.subsystem_assignments.some(
            (row) => row.member_ref === memberRef && row.subsystem_ref === sub.ref,
          );
          return (
            <button
              key={sub.ref}
              type="button"
              aria-pressed={on}
              className={`rounded-md border px-2 py-1 text-xs transition-colors ${
                on ? "border-navy bg-navy text-white" : "border-line bg-surface text-muted hover:border-navy"
              }`}
              onClick={() =>
                onChange({
                  ...ma,
                  subsystem_assignments: on
                    ? ma.subsystem_assignments.filter(
                        (row) => !(row.member_ref === memberRef && row.subsystem_ref === sub.ref),
                      )
                    : [
                        ...ma.subsystem_assignments,
                        { member_ref: memberRef, subsystem_ref: sub.ref, member_level: memberLevel ?? "main" },
                      ],
                })
              }
            >
              {sub.name}
            </button>
          );
        })}
      </div>
    ) : null;

  return (
    <section aria-label={dept.name} className="space-y-3 rounded-lg border border-line bg-canvas/40 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-navy">{dept.name}</h3>
        {dept.is_new ? <Badge tone="info">{tW("newBadge")}</Badge> : null}
        {!hasHead ? <Badge tone="warning">{tW("missingHead")}</Badge> : null}
        {dept.is_new && !hasMember ? <Badge tone="warning">{tW("missingMember")}</Badge> : null}
        {members.length > 1 ? (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            className="ms-auto"
            disabled={members.every((m) => isTicked(m.member_id))}
            onClick={() => onChange(members.reduce(tick, ma))}
          >
            {tW("selectAll")}
          </Button>
        ) : null}
      </div>

      {leaders.length > 0 ? (
        <ul className="space-y-1">
          {leaders.map((r) => (
            <li key={`${r.member_id}-${r.role_id}`} className="flex flex-wrap items-center gap-2 text-sm">
              <Lock className="size-3.5 text-muted" aria-hidden="true" />
              <span className="font-medium text-ink">
                {r.first_name} {r.last_name}
              </span>
              <span className="text-muted">{r.role_name}</span>
              <Badge tone="neutral">{tMem(`roleTypes.${r.role_type as RoleType}`)}</Badge>
            </li>
          ))}
          <li className="text-xs text-muted">{tW("leadersFixedHint")}</li>
        </ul>
      ) : null}

      {members.length > 0 ? (
        <ul className="space-y-2 border-t border-line pt-3">
          {members.map((m) => {
            const name = `${m.first_name} ${m.last_name}`;
            const on = isTicked(m.member_id);
            return (
              <li key={`${m.member_id}-${m.role_id}`} className="flex flex-wrap items-center gap-x-2 gap-y-1.5 text-sm">
                <label className="inline-flex cursor-pointer items-center gap-2">
                  <input
                    type="checkbox"
                    checked={on}
                    onChange={() =>
                      onChange(on ? removeFromDepartment(ma, m.member_id, dept.ref, subsystems) : tick(ma, m))
                    }
                  />
                  <span className="font-medium text-ink">{name}</span>
                </label>
                <span className="text-muted">{m.role_name}</span>
                {on ? chips(m.member_id, m.member_level, name) : null}
              </li>
            );
          })}
        </ul>
      ) : null}

      {added.length > 0 ? (
        <ul className="space-y-2 border-t border-line pt-3">
          {added.map((row) => {
            const name = nameOf.get(String(row.member_ref)) ?? String(row.member_ref);
            const info = roleInfo.get(String(row.role_ref));
            return (
              <li
                key={`${row.member_ref}-${row.role_ref}`}
                className="flex flex-wrap items-center gap-x-2 gap-y-1.5 text-sm"
              >
                <span className="font-medium text-ink">{name}</span>
                <span className="text-muted">{info?.name}</span>
                {info ? <Badge tone="neutral">{tMem(`roleTypes.${info.role_type}`)}</Badge> : null}
                <button
                  type="button"
                  aria-label={tW("removeNamed", { name })}
                  className="ms-auto inline-flex items-center gap-1 text-xs font-medium text-racing hover:underline"
                  onClick={() => onChange(removeFromDepartment(ma, row.member_ref, dept.ref, subsystems))}
                >
                  <Trash2 className="size-3.5" aria-hidden="true" />
                  {tW("removeItem")}
                </button>
                {info?.role_type === "member" ? chips(row.member_ref, row.member_level, name) : null}
              </li>
            );
          })}
        </ul>
      ) : null}

      <div className="space-y-2 border-t border-line pt-3">
        <p className="text-xs text-muted">{dept.is_new ? tW("newDeptTeamHint") : tW("addToDeptHint")}</p>
        <div className="grid items-end gap-2.5 sm:grid-cols-[2fr_2fr_1fr_auto]">
          <SelectField
            label={tW("personLabel")}
            value={personFree ? personRef : ""}
            onChange={(e) => setPersonRef(e.target.value)}
          >
            <option value="">{tW("choosePerson")}</option>
            {candidates.map((p) => (
              <option key={String(p.ref)} value={String(p.ref)}>
                {p.name}
              </option>
            ))}
          </SelectField>
          <SelectField label={tW("roleLabel")} value={role ? roleRef : ""} onChange={(e) => setRoleRef(e.target.value)}>
            <option value="">{tW("chooseRoleOption")}</option>
            {choices.map((r) => (
              <option key={String(r.ref)} value={String(r.ref)}>
                {r.name} ({tMem(`roleTypes.${r.role_type}`)})
              </option>
            ))}
          </SelectField>
          {role?.role_type === "member" ? (
            <SelectField
              label={tW("levelLabel")}
              value={level}
              onChange={(e) => setLevel(e.target.value as "main" | "junior")}
            >
              <option value="main">{tMem("levels.main")}</option>
              <option value="junior">{tMem("levels.junior")}</option>
            </SelectField>
          ) : (
            <span />
          )}
          <Button type="button" variant="secondary" disabled={!personFree || !role} onClick={addPerson}>
            <UserPlus className="size-4" aria-hidden="true" />
            {tW("addButton")}
          </Button>
        </div>
      </div>
    </section>
  );
}

/** The roles that can be given in this department: its own first; the general ones only when it has none. */
function roleChoices(
  dept: ParticipatingDeptOption,
  bootstrap: WizardBootstrap,
  newRoles: WizardState["roles"]["new_roles"],
): RoleChoice[] {
  const { can_create_roles: isAdmin, assignable_role_ids } = bootstrap.rights;
  const mayGive = (id: number) => isAdmin || assignable_role_ids.includes(id);
  const own: RoleChoice[] = [
    ...(typeof dept.ref === "number" ? rolesOfDepartment(dept.ref, bootstrap) : [])
      .filter((r) => mayGive(r.id))
      .map((r) => ({ ref: r.id, name: r.name, role_type: r.role_type })),
    ...newRoles.map((r) => ({ ref: r.temp_id, name: r.name, role_type: r.role_type })),
  ];
  const needed = (dept.is_new ? ["head_of_department", "member"] : ["member"]) as RoleType[];
  const general = bootstrap.roles.filter(
    (r) =>
      r.scope === "technical" &&
      r.project_id == null &&
      r.org_unit_id == null &&
      r.permission_group?.category !== "ranking" &&
      needed.includes(r.role_type) &&
      !own.some((o) => o.role_type === r.role_type) &&
      mayGive(r.id),
  );
  return [...own, ...general.map((r) => ({ ref: r.id, name: r.name, role_type: r.role_type }))];
}

/** People who are not in the ERP yet: once added here they can be chosen in the departments above. */
function Invitations({
  ma,
  bootstrap,
  allMembers,
  participatingDepts,
  emailCheck,
  checkingEmails,
  onCheckEmails,
  onChange,
}: Pick<
  StepPartTeamProps,
  "bootstrap" | "allMembers" | "participatingDepts" | "emailCheck" | "checkingEmails" | "onCheckEmails" | "onChange"
> & { ma: MembersAssignmentsState }) {
  const tW = useTranslations("Projects.wizard");
  const [first, setFirst] = useState("");
  const [last, setLast] = useState("");
  const [email, setEmail] = useState("");
  usePendingInput([first, last, email].filter((text) => text.trim()).join(" "));

  const address = email.trim().toLowerCase();
  const invitedTwice = ma.new_members.some((m) => m.email.toLowerCase() === address);
  const ready = Boolean(first.trim() && last.trim() && address && !invitedTwice);

  function invite() {
    if (!ready) return;
    onChange({
      ...ma,
      new_members: [
        ...ma.new_members,
        {
          temp_id: nextTempId(
            "tmp-mem-",
            ma.new_members.map((m) => m.temp_id),
          ),
          first_name: first.trim(),
          last_name: last.trim(),
          email: address,
        },
      ],
    });
    onCheckEmails([...ma.new_members.map((m) => m.email), address]);
    setFirst("");
    setLast("");
    setEmail("");
  }

  function withdraw(tempId: string) {
    const others = <T extends { member_ref: MemberRef }>(row: T) => row.member_ref !== tempId;
    onChange({
      ...ma,
      new_members: ma.new_members.filter((m) => m.temp_id !== tempId),
      project_manager_ref: ma.project_manager_ref === tempId ? null : ma.project_manager_ref,
      org_memberships: ma.org_memberships.filter(others),
      project_members: ma.project_members.filter(others),
      subsystem_assignments: ma.subsystem_assignments.filter(others),
    });
  }

  return (
    <section aria-label={tW("inviteMember")} className="space-y-3 border-t border-line pt-4">
      <h3 className="text-xs font-semibold tracking-wider text-muted uppercase">{tW("inviteMember")}</h3>
      <p className="text-xs text-muted">{tW("inviteHint")}</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField label={tW("firstName")} value={first} onChange={(e) => setFirst(e.target.value)} />
        <TextField label={tW("lastName")} value={last} onChange={(e) => setLast(e.target.value)} />
        <TextField
          label={tW("email")}
          type="email"
          valueDir="ltr"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </div>
      <Button type="button" variant="secondary" size="sm" disabled={!ready} onClick={invite}>
        <UserPlus className="size-4" aria-hidden="true" />
        {tW("addInviteToRoster")}
      </Button>
      {ma.new_members.length > 0 ? (
        <>
          <ul className="space-y-1.5">
            {ma.new_members.map((m) => {
              const known = emailCheck?.existing.find((hit) => hit.email.toLowerCase() === m.email.toLowerCase());
              const member = known ? allMembers.find((row) => row.id === known.member_id) : undefined;
              return (
                <li key={m.temp_id} className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-medium text-ink">
                    {m.first_name} {m.last_name}
                  </span>
                  <bdi className="text-muted">{m.email}</bdi>
                  {known ? <Badge tone="danger">{tW("emailExisting")}</Badge> : null}
                  {emailCheck?.invalid.includes(m.email) ? <Badge tone="danger">{tW("emailInvalid")}</Badge> : null}
                  {member ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={() =>
                        onChange(
                          addMemberWithHeldRoles(
                            replaceInviteWithMember(ma, m.email, member.id),
                            member,
                            participatingDepts,
                            bootstrap,
                          ),
                        )
                      }
                    >
                      {tW("useExistingMemberInstead")}
                    </Button>
                  ) : null}
                  <button
                    type="button"
                    aria-label={tW("removeNamed", { name: `${m.first_name} ${m.last_name}` })}
                    className="ms-auto inline-flex items-center gap-1 text-xs font-medium text-racing hover:underline"
                    onClick={() => withdraw(m.temp_id)}
                  >
                    <Trash2 className="size-3.5" aria-hidden="true" />
                    {tW("removeItem")}
                  </button>
                </li>
              );
            })}
          </ul>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            loading={checkingEmails}
            onClick={() => onCheckEmails(ma.new_members.map((m) => m.email))}
          >
            <MailCheck className="size-4" aria-hidden="true" />
            {tW("checkEmails")}
          </Button>
        </>
      ) : null}
    </section>
  );
}
