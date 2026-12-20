import type { Member, Membership, OrgUnit, UnitType } from "@/features/members/api";
import { currentMemberships } from "@/features/members/memberships";

export type UnitPerson = { member: Member; membership: Membership };

export type UnitNode = {
  unit: OrgUnit;
  /** People with a direct active membership on this unit: leaders first, then by name. */
  people: UnitPerson[];
  /**
   * Every distinct individual in this unit and all descendant units below it without exception,
   * preferring their direct membership on this unit, else their primary operational membership
   * inside the subtree. Sorted leaders first, then by name (`allPeople.length === total`).
   */
  allPeople: UnitPerson[];
  children: UnitNode[];
  /** Distinct people in this unit and every unit below it. */
  total: number;
};

// Order of the branches under a unit: governing bodies before departments, technical teams & depts after.
const TYPE_ORDER: UnitType[] = [
  "root",
  "governing_body",
  "club_department",
  "club_pole",
  "fs_team",
  "fs_department",
  "technical_team",
  "technical_department",
];

function byName(a: UnitPerson, b: UnitPerson) {
  return a.member.last_name.localeCompare(b.member.last_name) || a.member.first_name.localeCompare(b.member.first_name);
}

function byLeadershipThenName(a: UnitPerson, b: UnitPerson) {
  return Number(!!b.membership.role.is_leadership) - Number(!!a.membership.role.is_leadership) || byName(a, b);
}

/** Priority score for picking the best representative membership for an individual inside a subtree (lower wins). */
function membershipRank(person: UnitPerson, rootUnitId: number): number {
  if (person.membership.org_unit.id === rootUnitId) {
    return 0;
  }
  if (person.membership.is_primary) {
    return 1;
  }
  if (person.membership.org_unit.type !== "governing_body") {
    return 2;
  }
  return 3;
}

/** The tree of the active units, each with its direct members and full recursive subtree members. */
export function buildOrgChart(units: OrgUnit[], members: Member[], today: string): UnitNode[] {
  const peopleByUnit = new Map<number, UnitPerson[]>();
  for (const member of members) {
    for (const membership of currentMemberships(member.memberships, today)) {
      const list = peopleByUnit.get(membership.org_unit.id) ?? [];
      list.push({ member, membership });
      peopleByUnit.set(membership.org_unit.id, list);
    }
  }

  const active = units.filter((unit) => unit.is_active !== false);
  const ids = new Set(active.map((unit) => unit.id));
  const childrenOf = new Map<number | null, OrgUnit[]>();
  for (const unit of active) {
    // A unit whose parent is missing or inactive is shown at the top rather than lost.
    const parent = unit.parent != null && ids.has(unit.parent) ? unit.parent : null;
    childrenOf.set(parent, [...(childrenOf.get(parent) ?? []), unit]);
  }

  function build(unit: OrgUnit): UnitNode {
    const people = [...(peopleByUnit.get(unit.id) ?? [])].sort(byLeadershipThenName);
    const children = sortUnits(childrenOf.get(unit.id) ?? []).map(build);

    const bestByMember = new Map<number, UnitPerson>();
    const consider = (candidate: UnitPerson) => {
      const existing = bestByMember.get(candidate.member.id);
      if (!existing || membershipRank(candidate, unit.id) < membershipRank(existing, unit.id)) {
        bestByMember.set(candidate.member.id, candidate);
      }
    };
    people.forEach(consider);
    for (const child of children) {
      child.allPeople.forEach(consider);
    }
    const allPeople = [...bestByMember.values()].sort(byLeadershipThenName);
    return { unit, people, allPeople, children, total: allPeople.length };
  }

  return sortUnits(childrenOf.get(null) ?? []).map(build);
}

function sortUnits(units: OrgUnit[]) {
  return [...units].sort(
    (a, b) => TYPE_ORDER.indexOf(a.type) - TYPE_ORDER.indexOf(b.type) || a.name.localeCompare(b.name),
  );
}
