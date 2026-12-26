"use client";

import { Lock, MailCheck, Trash2, UserPlus, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { Member, RoleType } from "@/features/members/api";
import { currentMemberships } from "@/features/members/memberships";
import { clubToday } from "@/lib/dates";
import type { WizardBootstrap, WizardCheckEmailsResponse } from "../wizard-api";
import { usePendingInput } from "./pending-input";
import {
  addMemberWithHeldRoles,
  getDepartmentActiveRoster,
  giveDepartmentRole,
  isTeamBoardLeadRoleSpec,
  isTeamBoardManagerRoleSpec,
  removeDepartmentRole,
  removeFromDepartment,
  replaceInviteWithMember,
  rolesOfDepartment,
  setMemberLevel,
  setSoleHolder,
  setTeamLead,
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

type StepDepartmentTeamProps = {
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
/** Someone who can be chosen: a member, or a person invited in this draft. `about` is what they do in the club. */
type Person = { ref: MemberRef; name: string; about: string };

/** How many people the list shows before it asks to search. */
const LIST_LIMIT = 30;

function plain(text: string): string {
  return text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();
}

/**
 * The people of a technical project, one block per department: its head (one person), then its members with their
 * subsystems. In a Part, the head and the admins of an existing department come with it and do not change.
 */
export function StepDepartmentTeam({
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
}: StepDepartmentTeamProps) {
  const tW = useTranslations("Projects.wizard");
  const ma = state.members_assignments;
  const isPart = state.basics.hierarchy_role === "part";
  const today = clubToday(new Date());
  const people: Person[] = [
    ...ma.new_members.map((m) => ({
      ref: m.temp_id,
      name: `${m.first_name} ${m.last_name}`,
      about: tW("newInviteBadge"),
    })),
    ...allMembers
      .filter((m) => m.status !== "alumni")
      .map((m) => ({
        ref: m.id,
        name: `${m.first_name} ${m.last_name}`,
        about: currentMemberships(m.memberships, today)
          .map((row) => `${row.role.name}, ${row.org_unit.name}`)
          .join(" · "),
      }))
      .sort((a, b) => a.name.localeCompare(b.name)),
  ];

  return (
    <div className="space-y-6">
      {isPart && canNameManager ? (
        <div className="max-w-md">
          <PersonSelect
            label={tW("mandatoryPm")}
            none={tW("choosePm")}
            people={people}
            value={ma.project_manager_ref}
            onChange={(ref) => onChange({ ...ma, project_manager_ref: ref, project_manager_role_ref: null })}
          />
        </div>
      ) : null}

      {participatingDepts.length === 0 ? <Alert tone="info">{tW("partNeedsDepartments")}</Alert> : null}
      {participatingDepts.map((dept) => (
        <DepartmentTeam
          key={String(dept.ref)}
          dept={dept}
          state={state}
          bootstrap={bootstrap}
          allMembers={allMembers}
          people={people}
          canNameManager={canNameManager}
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

/** A place that one person holds: choosing someone else replaces them. */
function PersonSelect({
  label,
  none,
  people,
  value,
  onChange,
}: {
  label: string;
  none: string;
  people: Person[];
  value: MemberRef | null;
  onChange: (ref: MemberRef | null) => void;
}) {
  return (
    <SelectField
      label={label}
      value={value != null ? String(value) : ""}
      onChange={(e) => onChange(people.find((p) => String(p.ref) === e.target.value)?.ref ?? null)}
    >
      <option value="">{none}</option>
      {people.map((p) => (
        <option key={String(p.ref)} value={String(p.ref)}>
          {p.name}
        </option>
      ))}
    </SelectField>
  );
}

function DepartmentTeam({
  dept,
  state,
  bootstrap,
  allMembers,
  people,
  canNameManager,
  subsystems,
  onChange,
}: {
  dept: ParticipatingDeptOption;
  state: WizardState;
  bootstrap: WizardBootstrap;
  allMembers: Member[];
  people: Person[];
  canNameManager: boolean;
  subsystems: UnifiedSubsystemOption[];
  onChange: (next: MembersAssignmentsState) => void;
}) {
  const tW = useTranslations("Projects.wizard");
  const tMem = useTranslations("Member");
  const [adding, setAdding] = useState(false);
  const [headRoleRef, setHeadRoleRef] = useState("");

  const ma = state.members_assignments;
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
  const heldIds = new Set<MemberRef>(roster.map((r) => r.member_id));
  // The members the department already has, each with their roles.
  const members = new Map<number, typeof roster>();
  for (const entry of roster) {
    if (entry.role_type !== "member" || leaderIds.has(entry.member_id)) continue;
    members.set(entry.member_id, [...(members.get(entry.member_id) ?? []), entry]);
  }

  const newRoles = state.roles.new_roles.filter((r) => String(r.org_unit_ref) === String(dept.ref));
  const roleInfo = new Map<string, { name: string; role_type: RoleType }>([
    ...bootstrap.roles.map((r) => [String(r.id), r] as const),
    ...newRoles.map((r) => [r.temp_id, r] as const),
  ]);
  const refsOfType = (type: RoleType) =>
    new Set([...roleInfo].filter(([, role]) => role.role_type === type).map(([ref]) => ref));
  const memberRoleRefs = refsOfType("member");
  const headRoleRefs = refsOfType("head_of_department");

  const lead = dept.is_new && dept.is_team_board ? newRoles.find(isTeamBoardLeadRoleSpec) : undefined;
  const manager = dept.is_new && dept.is_team_board ? newRoles.find(isTeamBoardManagerRoleSpec) : undefined;
  const board = lead
    ? { org_unit_ref: dept.ref, lead_role_ref: lead.temp_id, manager_role_ref: manager?.temp_id ?? null }
    : null;

  const rows = ma.org_memberships.filter((row) => String(row.org_unit_ref) === String(dept.ref));
  const holderOf = (refs: Set<string>) => rows.find((row) => refs.has(String(row.role_ref)))?.member_ref ?? null;
  const fixedHead = leaders.some((r) => r.role_type === "head_of_department");
  const hasMember = rows.some((row) => memberRoleRefs.has(String(row.role_ref)));

  const canCreateRoles = bootstrap.rights.can_create_roles;
  const choices = roleChoices(dept, bootstrap, newRoles);
  const headRoles = choices.filter((r) => r.role_type === "head_of_department");
  const offeredHeadRefs = new Set(headRoles.map((r) => String(r.ref)));
  const head = holderOf(offeredHeadRefs);
  const headRole =
    headRoles.find((r) => String(r.ref) === headRoleRef) ??
    headRoles.find((r) => rows.some((row) => String(row.role_ref) === String(r.ref))) ??
    headRoles[0];
  // An existing department takes new members only: its people keep their role.
  const teamRoles = choices.filter(
    (r) =>
      (r.role_type === "member" || (dept.is_new && r.role_type === "admin")) &&
      r.ref !== lead?.temp_id &&
      r.ref !== manager?.temp_id,
  );
  const newcomers = people.filter((p) => !heldIds.has(p.ref));

  // Everyone chosen here who is not listed above with the department's own people, with all their roles.
  // A role the department does not offer is listed too, so that it can be removed.
  const headFieldRefs = dept.is_team_board || fixedHead ? [] : offeredHeadRefs;
  const soleRefs = new Set([...headFieldRefs, ...[lead?.temp_id, manager?.temp_id].filter((ref) => ref !== undefined)]);
  const teamRows = rows.filter((row) => !heldIds.has(row.member_ref) && !soleRefs.has(String(row.role_ref)));
  const team = [...new Set(teamRows.map((row) => row.member_ref))];
  const nameOf = new Map(people.map((p) => [p.ref, p.name]));
  const nobodyOn = subsystems.filter((sub) => !ma.subsystem_assignments.some((row) => row.subsystem_ref === sub.ref));

  const isTicked = (memberId: number) => rows.some((row) => row.member_ref === memberId);
  const tick = (from: MembersAssignmentsState, entries: typeof roster) =>
    entries.reduce(
      (next, entry) =>
        giveDepartmentRole(next, {
          member_ref: entry.member_id,
          org_unit_ref: dept.ref,
          role_ref: entry.role_id,
          member_level: entry.member_level,
        }),
      from,
    );
  const levelOf = (ref: MemberRef) =>
    rows.find((row) => row.member_ref === ref && memberRoleRefs.has(String(row.role_ref)))?.member_level ?? "main";

  function setHead(ref: MemberRef | null, role = headRole) {
    if (!role) return;
    onChange(
      setSoleHolder(ma, { org_unit_ref: dept.ref, role_ref: role.ref }, ref, headRoleRefs, memberRoleRefs, subsystems),
    );
  }

  const chips = (memberRef: MemberRef, name: string) =>
    subsystems.length > 0 ? (
      <div
        className="flex w-full flex-wrap items-center gap-1.5 ps-6"
        role="group"
        aria-label={tW("subsystemsOf", { name })}
      >
        <span className="text-xs text-muted">{tW("steps.subsystems")}</span>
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
                        { member_ref: memberRef, subsystem_ref: sub.ref, member_level: levelOf(memberRef) },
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
    <section aria-label={dept.name} className="space-y-4 rounded-lg border border-line bg-canvas/40 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-navy">{dept.name}</h3>
        {dept.is_new ? <Badge tone="info">{tW("newBadge")}</Badge> : null}
        {board ? (
          ma.project_manager_ref == null ? (
            <Badge tone="warning">{tW("missingNamedRole", { role: lead!.name })}</Badge>
          ) : null
        ) : (
          <>
            {!dept.is_team_board && !fixedHead && head == null ? (
              <Badge tone="warning">{tW("missingHead")}</Badge>
            ) : null}
            {dept.is_new && !hasMember ? <Badge tone="warning">{tW("missingMember")}</Badge> : null}
          </>
        )}
      </div>

      {board && lead && canNameManager ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <PersonSelect
            label={tW("mandatoryTeamLead", { role: lead.name })}
            none={tW("chooseTeamLead", { role: lead.name })}
            people={people}
            value={ma.project_manager_ref}
            onChange={(ref) => onChange(setTeamLead(ma, board, ref))}
          />
          {manager ? (
            <PersonSelect
              label={tW("optionalTeamManager", { role: manager.name })}
              none={tW("chooseOptionalTeamManager")}
              people={people.filter((p) => p.ref !== ma.project_manager_ref)}
              value={holderOf(new Set([manager.temp_id]))}
              onChange={(ref) =>
                onChange(
                  setSoleHolder(
                    ma,
                    { org_unit_ref: dept.ref, role_ref: manager.temp_id },
                    ref,
                    new Set([manager.temp_id]),
                    memberRoleRefs,
                    subsystems,
                  ),
                )
              }
            />
          ) : null}
        </div>
      ) : null}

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

      {!dept.is_team_board && !fixedHead ? (
        headRole ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <PersonSelect
              label={headRoles.length > 1 ? tW("headLabel") : tW("headLabelWithRole", { role: headRole.name })}
              none={tW("chooseHead")}
              people={newcomers}
              value={head}
              onChange={(ref) => setHead(ref)}
            />
            {headRoles.length > 1 ? (
              <SelectField
                label={tW("headRoleLabel")}
                value={String(headRole.ref)}
                onChange={(e) => {
                  setHeadRoleRef(e.target.value);
                  if (head != null)
                    setHead(
                      head,
                      headRoles.find((r) => String(r.ref) === e.target.value),
                    );
                }}
              >
                {headRoles.map((r) => (
                  <option key={String(r.ref)} value={String(r.ref)}>
                    {r.name}
                  </option>
                ))}
              </SelectField>
            ) : null}
          </div>
        ) : (
          <p className="text-xs text-muted">{tW(canCreateRoles ? "noHeadRole" : "noHeadRoleAskAdmin")}</p>
        )
      ) : null}

      {!board || teamRoles.length > 0 ? (
        <div className="space-y-3 border-t border-line pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-sm font-semibold text-ink">
              {tW("teamMembersTitle", {
                count: String(new Set([...team, ...[...members.keys()].filter(isTicked)]).size),
              })}
            </h4>
            {members.size > 1 ? (
              <Button
                type="button"
                size="sm"
                variant="ghost"
                disabled={[...members.keys()].every(isTicked)}
                onClick={() => onChange([...members.values()].reduce(tick, ma))}
              >
                {tW("selectAll")}
              </Button>
            ) : null}
          </div>

          {members.size > 0 ? (
            <ul className="space-y-2">
              {[...members].map(([id, entries]) => {
                const name = `${entries[0].first_name} ${entries[0].last_name}`;
                const on = isTicked(id);
                return (
                  <li key={id} className="flex flex-wrap items-center gap-x-2 gap-y-1.5 text-sm">
                    <label className="inline-flex cursor-pointer items-center gap-2">
                      <input
                        type="checkbox"
                        className="size-4 shrink-0 accent-navy"
                        checked={on}
                        onChange={() =>
                          onChange(on ? removeFromDepartment(ma, id, dept.ref, subsystems) : tick(ma, entries))
                        }
                      />
                      <span className="font-medium text-ink">{name}</span>
                    </label>
                    <span className="text-muted">{entries.map((entry) => entry.role_name).join(" · ")}</span>
                    {on ? chips(id, name) : null}
                  </li>
                );
              })}
            </ul>
          ) : null}

          {team.length > 0 ? (
            <ul className="divide-y divide-line">
              {team.map((ref) => {
                const name = nameOf.get(ref) ?? String(ref);
                const held = teamRows.filter((row) => row.member_ref === ref);
                const isMember = held.some((row) => memberRoleRefs.has(String(row.role_ref)));
                return (
                  <li key={String(ref)} className="flex flex-wrap items-center gap-x-2 gap-y-1.5 py-2 text-sm">
                    <span className="font-medium text-ink">{name}</span>
                    {held.map((row) => {
                      const roleName = roleInfo.get(String(row.role_ref))?.name ?? String(row.role_ref);
                      return (
                        <span
                          key={String(row.role_ref)}
                          className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2 py-0.5 text-xs text-ink"
                        >
                          {roleName}
                          {held.length > 1 ? (
                            <button
                              type="button"
                              aria-label={tW("removeRoleOf", { role: roleName, name })}
                              className="text-muted hover:text-racing-strong"
                              onClick={() => onChange(removeDepartmentRole(ma, row, memberRoleRefs, subsystems))}
                            >
                              <X className="size-3" aria-hidden="true" />
                            </button>
                          ) : null}
                        </span>
                      );
                    })}
                    {isMember ? (
                      <select
                        aria-label={tW("levelOf", { name })}
                        className="rounded-md border border-line bg-surface px-1.5 py-0.5 text-xs text-ink"
                        value={levelOf(ref)}
                        onChange={(e) =>
                          onChange(
                            setMemberLevel(
                              ma,
                              ref,
                              dept.ref,
                              e.target.value as "main" | "junior",
                              memberRoleRefs,
                              subsystems,
                            ),
                          )
                        }
                      >
                        <option value="main">{tMem("levels.main")}</option>
                        <option value="junior">{tMem("levels.junior")}</option>
                      </select>
                    ) : null}
                    <button
                      type="button"
                      aria-label={tW("removeNamed", { name })}
                      className="ms-auto inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-racing-strong hover:underline"
                      onClick={() =>
                        onChange(
                          held.reduce((next, row) => removeDepartmentRole(next, row, memberRoleRefs, subsystems), ma),
                        )
                      }
                    >
                      <Trash2 className="size-3.5" aria-hidden="true" />
                      {tW("removeItem")}
                    </button>
                    {isMember ? chips(ref, name) : null}
                  </li>
                );
              })}
            </ul>
          ) : null}

          {teamRoles.length === 0 ? (
            <p className="text-xs text-muted">{tW(canCreateRoles ? "noMemberRole" : "noMemberRoleAskAdmin")}</p>
          ) : adding ? (
            <PeoplePicker
              deptName={dept.name}
              people={newcomers}
              roles={teamRoles}
              has={(ref, role) =>
                rows.some((row) => row.member_ref === ref && String(row.role_ref) === String(role.ref))
              }
              onToggle={(ref, role, on) =>
                onChange(
                  on
                    ? giveDepartmentRole(ma, {
                        member_ref: ref,
                        org_unit_ref: dept.ref,
                        role_ref: role.ref,
                        member_level: role.role_type === "member" ? levelOf(ref) : null,
                      })
                    : removeDepartmentRole(
                        ma,
                        { member_ref: ref, org_unit_ref: dept.ref, role_ref: role.ref },
                        memberRoleRefs,
                        subsystems,
                      ),
                )
              }
              onClose={() => setAdding(false)}
            />
          ) : (
            <Button type="button" variant="secondary" size="sm" onClick={() => setAdding(true)}>
              <UserPlus className="size-4" aria-hidden="true" />
              {tW("addMembers")}
            </Button>
          )}

          {nobodyOn.length > 0 ? (
            <p className="text-xs text-muted">
              {tW("subsystemsWithoutPeople", { names: nobodyOn.map((sub) => sub.name).join(", ") })}
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

/** Search people and tick several of them for one role. */
function PeoplePicker({
  deptName,
  people,
  roles,
  has,
  onToggle,
  onClose,
}: {
  deptName: string;
  people: Person[];
  roles: RoleChoice[];
  has: (ref: MemberRef, role: RoleChoice) => boolean;
  onToggle: (ref: MemberRef, role: RoleChoice, on: boolean) => void;
  onClose: () => void;
}) {
  const tW = useTranslations("Projects.wizard");
  const tMem = useTranslations("Member");
  const [query, setQuery] = useState("");
  const [roleRef, setRoleRef] = useState("");
  const role = roles.find((r) => String(r.ref) === roleRef) ?? roles[0];
  const words = plain(query).split(/\s+/).filter(Boolean);
  const found = people.filter((p) => words.every((word) => plain(`${p.name} ${p.about}`).includes(word)));

  return (
    <div
      role="group"
      aria-label={tW("addMembersTo", { unit: deptName })}
      className="space-y-3 rounded-lg border border-navy/30 bg-surface p-3"
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={tW("searchPeople")}
          placeholder={tW("searchPeopleHint")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {roles.length > 1 ? (
          <SelectField label={tW("roleToGive")} value={String(role.ref)} onChange={(e) => setRoleRef(e.target.value)}>
            {roles.map((r) => (
              <option key={String(r.ref)} value={String(r.ref)}>
                {r.name} ({tMem(`roleTypes.${r.role_type}`)})
              </option>
            ))}
          </SelectField>
        ) : (
          <p className="self-end pb-2 text-sm text-muted">{tW("roleGiven", { role: role.name })}</p>
        )}
      </div>
      <ul className="max-h-64 divide-y divide-line overflow-y-auto rounded-md border border-line">
        {found.slice(0, LIST_LIMIT).map((p) => {
          const on = has(p.ref, role);
          return (
            <li key={String(p.ref)}>
              <label className="flex cursor-pointer items-start gap-2 px-3 py-2 text-sm hover:bg-canvas">
                <input
                  type="checkbox"
                  className="mt-0.5 size-4 shrink-0 accent-navy"
                  checked={on}
                  onChange={() => onToggle(p.ref, role, !on)}
                />
                <span className="min-w-0">
                  <span className="block font-medium text-ink">{p.name}</span>
                  {p.about ? <span className="block truncate text-xs text-muted">{p.about}</span> : null}
                </span>
              </label>
            </li>
          );
        })}
        {found.length === 0 ? <li className="px-3 py-2 text-sm text-muted">{tW("nobodyFound")}</li> : null}
        {found.length > LIST_LIMIT ? (
          <li className="px-3 py-2 text-xs text-muted">
            {tW("morePeople", { count: String(found.length - LIST_LIMIT) })}
          </li>
        ) : null}
      </ul>
      <Button type="button" variant="secondary" size="sm" onClick={onClose}>
        {tW("doneAdding")}
      </Button>
    </div>
  );
}

/**
 * The roles that can be given in this department: its own only. Whoever cannot create roles still needs the general
 * ones to staff a department they create.
 */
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
  if (!dept.is_new || isAdmin) return own;
  const general = bootstrap.roles.filter(
    (r) =>
      r.scope === "technical" &&
      r.project_id == null &&
      r.org_unit_id == null &&
      r.permission_group?.category !== "ranking" &&
      r.role_type !== "admin" &&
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
  StepDepartmentTeamProps,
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
      <h3 className="text-sm font-semibold text-ink">{tW("inviteMember")}</h3>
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
                    className="ms-auto inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-racing-strong hover:underline"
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
