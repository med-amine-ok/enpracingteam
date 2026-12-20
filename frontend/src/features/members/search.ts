import type {
  DirectoryLevelFilter,
  DirectoryOrgFilters,
  DirectoryPrimaryUnitFilter,
  DirectoryRoleTypeFilter,
  DirectorySubUnitFilter,
  Member,
  MemberLevel,
  MemberStatus,
  OrgUnit,
  RoleType,
} from "./api";
import { currentMemberships } from "./memberships";

const TECHNICAL_TEAM_TYPES = new Set<OrgUnit["type"]>(["fs_team", "technical_team"]);

const FALLBACK_LEVELS: DirectoryLevelFilter[] = [
  { member_level: "main", label: "Main" },
  { member_level: "junior", label: "Junior" },
];

const FALLBACK_ROLE_TYPES: Array<{ role_type: RoleType; label: string }> = [
  { role_type: "member", label: "Member" },
  { role_type: "head_of_department", label: "Head of department" },
  { role_type: "admin", label: "Admin" },
];

export type StatusFilter = MemberStatus | "all";

export type DirectoryFilters = {
  query: string;
  /** Only members currently in this unit or any of its descendant units (null: every unit). */
  unitId: number | null;
  /** Only members holding an active role of this role_type within the selected unit (null: any role type). */
  roleType?: RoleType | null;
  /** Only members holding this member_level on the matching active membership (null: any level). */
  memberLevel?: MemberLevel | null;
  status: StatusFilter;
};

/**
 * Text as compared by the search: lower case, without accents (é → e) or Arabic short vowels and
 * tatweel, so "helene" finds "Hélène".
 */
export function normalizeText(text: string) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f\u0610-\u061a\u064b-\u065f\u0670\u0640]/g, "")
    .toLowerCase()
    .trim();
}

/**
 * Purely recursive, cycle-safe set of `rootId` plus every descendant unit ID below it in `units`.
 * Ensures any parent org unit (e.g. ENP Racing Team, Formula Student Team, MATE ROV Team, or any
 * custom parent unit) automatically includes all members of all its child units without hardcoding.
 */
export function descendantUnitIds(units: OrgUnit[], rootId: number): Set<number> {
  const childrenByParent = new Map<number, number[]>();
  for (const u of units) {
    if (u.parent != null) {
      const list = childrenByParent.get(u.parent);
      if (list) {
        list.push(u.id);
      } else {
        childrenByParent.set(u.parent, [u.id]);
      }
    }
  }
  const result = new Set<number>([rootId]);
  const stack = [rootId];
  while (stack.length > 0) {
    const current = stack.pop()!;
    for (const childId of childrenByParent.get(current) ?? []) {
      if (!result.has(childId)) {
        result.add(childId);
        stack.push(childId);
      }
    }
  }
  return result;
}

/** Cycle-safe list of ancestor unit names walking upward from `unitId` in `units`. */
export function ancestorUnitNames(units: OrgUnit[], unitId: number): string[] {
  const byId = new Map<number, OrgUnit>();
  for (const u of units) {
    byId.set(u.id, u);
  }
  const names: string[] = [];
  const seen = new Set<number>([unitId]);
  let current = byId.get(unitId);
  while (current?.parent != null && !seen.has(current.parent)) {
    seen.add(current.parent);
    const parent = byId.get(current.parent);
    if (!parent) {
      break;
    }
    names.push(parent.name);
    if (parent.short_name) {
      names.push(parent.short_name);
    }
    current = parent;
  }
  return names;
}

/** Every word of `query` appears in the member's name, e-mail, skills, units (including parent units) or roles. */
export function memberMatches(member: Member, query: string, today: string, units?: OrgUnit[]) {
  const words = normalizeText(query).split(/\s+/).filter(Boolean);
  if (words.length === 0) {
    return true;
  }
  const memberships = currentMemberships(member.memberships, today);
  const text = normalizeText(
    [
      member.first_name,
      member.last_name,
      member.email,
      member.skill ?? "",
      ...memberships.flatMap((membership) => [
        membership.org_unit.name,
        membership.role.name,
        ...(units ? ancestorUnitNames(units, membership.org_unit.id) : []),
      ]),
    ].join(" "),
  );
  return words.every((word) => text.includes(word));
}

/**
 * Purely hierarchy/type-driven mirror of `GET /api/org-units/directory-filters/` (zero hardcoding):
 *   - `root`: the club root unit (acts as "All units").
 *   - `club_departments`: every active `club_department` unit (plus any non-team child units).
 *   - `project_teams`: every active technical/project team (`fs_team`, `technical_team`), each exposing
 *     `has_sub_unit_filter = true` and all of its active direct child units.
 */
export function deriveDirectoryOrgFilters(units: OrgUnit[], members?: Member[]): DirectoryOrgFilters {
  const active = units.filter((u) => u.is_active !== false);
  const childrenByParent = new Map<number | null, OrgUnit[]>();
  for (const u of active) {
    const key = u.parent ?? null;
    const list = childrenByParent.get(key);
    if (list) {
      list.push(u);
    } else {
      childrenByParent.set(key, [u]);
    }
  }
  const byName = (a: OrgUnit, b: OrgUnit) => a.name.localeCompare(b.name) || a.id - b.id;
  const toSub = (u: OrgUnit): DirectorySubUnitFilter => ({
    id: u.id,
    code: u.code ?? null,
    name: u.name,
    short_name: u.short_name ?? "",
    type: u.type,
    parent: u.parent ?? null,
    member_count: u.member_count,
  });

  const rootUnit = active.find((u) => u.type === "root") ?? active.find((u) => u.parent == null) ?? null;

  const club_departments: DirectoryPrimaryUnitFilter[] = active
    .filter((u) => u.type === "club_department")
    .sort(byName)
    .map((dept) => {
      const sub_units = (childrenByParent.get(dept.id) ?? [])
        .filter((c) => !TECHNICAL_TEAM_TYPES.has(c.type))
        .sort(byName)
        .map(toSub);
      return {
        ...toSub(dept),
        has_sub_unit_filter: sub_units.length > 0,
        sub_units,
      };
    });

  const project_teams: DirectoryPrimaryUnitFilter[] = active
    .filter((u) => TECHNICAL_TEAM_TYPES.has(u.type))
    .sort(byName)
    .map((team) => {
      const sub_units = (childrenByParent.get(team.id) ?? []).sort(byName).map(toSub);
      return {
        ...toSub(team),
        has_sub_unit_filter: true,
        sub_units,
      };
    });

  // Dynamically identify non-leadership role types from memberships when available, mirroring backend.
  const nonLeadershipRoleTypes = new Set<RoleType>();
  for (const m of members ?? []) {
    for (const ms of m.memberships) {
      if (!ms.role.is_leadership) {
        nonLeadershipRoleTypes.add(ms.role.role_type);
      }
    }
  }
  if (nonLeadershipRoleTypes.size === 0) {
    nonLeadershipRoleTypes.add("member");
  }

  const role_types: DirectoryRoleTypeFilter[] = FALLBACK_ROLE_TYPES.map((item) => {
    const hasLevel = nonLeadershipRoleTypes.has(item.role_type);
    return {
      role_type: item.role_type,
      label: item.label,
      has_level_filter: hasLevel,
      levels: hasLevel ? FALLBACK_LEVELS : [],
    };
  });

  return {
    root: rootUnit ? toSub(rootUnit) : null,
    club_departments,
    project_teams,
    role_types,
  };
}

export function filterMembers(
  members: Member[],
  { query, unitId, roleType = null, memberLevel = null, status }: DirectoryFilters,
  today: string,
  units?: OrgUnit[],
) {
  // The root org unit (e.g. ENP Racing Team) represents all units in the club without excluding
  // alumni or members whose memberships ended.
  const isRootUnit =
    unitId !== null && Boolean(units?.some((u) => u.id === unitId && u.type === "root" && u.parent == null));
  const allowedUnits =
    unitId === null || isRootUnit ? null : units ? descendantUnitIds(units, unitId) : new Set([unitId]);
  const needsMembershipMatch = allowedUnits !== null || roleType !== null || memberLevel !== null;

  return members.filter((member) => {
    if (status !== "all" && (member.status ?? "active") !== status) {
      return false;
    }
    if (needsMembershipMatch) {
      // Every active-membership filter (unit/sub-unit, role_type, member_level) must match on
      // the SAME active membership so e.g. a dept head on Executive Bureau doesn't leak as a dept admin.
      const matchesMembership = currentMemberships(member.memberships, today).some(
        (membership) =>
          (allowedUnits === null || allowedUnits.has(membership.org_unit.id)) &&
          (roleType === null || membership.role.role_type === roleType) &&
          (memberLevel === null || membership.member_level === memberLevel),
      );
      if (!matchesMembership) {
        return false;
      }
    }
    return memberMatches(member, query, today, units);
  });
}
