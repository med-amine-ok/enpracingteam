import { describe, expect, it } from "vitest";
import { member, membership, role, unit } from "@/test/fixtures";
import { allowedScopesOfUnit, scopeOfUnit } from "./api";
import { currentMemberships, pastMemberships } from "./memberships";
import {
  ancestorUnitNames,
  deriveDirectoryOrgFilters,
  descendantUnitIds,
  filterMembers,
  memberMatches,
  normalizeText,
} from "./search";

const TODAY = "2026-10-18";
const media = unit(1, "Media & Scientific Journalism Department");
const powertrain = unit(2, "Powertrain", { type: "fs_department" });
const journalist = role(1, "Lead Journalist", { is_leadership: true });
const engineer = role(2, "Powertrain Engineer");

describe("memberships", () => {
  const ongoing = membership(media, journalist);
  const endsToday = membership(powertrain, engineer, { end_date: TODAY, is_primary: true });
  const ended = membership(powertrain, engineer, { end_date: "2026-06-30" });
  const older = membership(media, engineer, { end_date: "2025-06-30" });

  it("current ones: not ended yet, primary first", () => {
    expect(currentMemberships([ongoing, ended, endsToday], TODAY)).toEqual([endsToday, ongoing]);
  });

  it("past ones: most recent first", () => {
    expect(pastMemberships([older, ongoing, ended], TODAY)).toEqual([ended, older]);
  });
});

describe("search", () => {
  const helene = member(1, "Hélène", "Démo", {
    skill: "SolidWorks, ANSYS",
    memberships: [membership(media, journalist)],
  });
  const karim = member(2, "Karim", "Demo", {
    status: "alumni",
    memberships: [membership(powertrain, engineer), membership(media, engineer, { end_date: "2026-01-31" })],
  });

  it("ignores accents, case and Arabic short vowels", () => {
    expect(normalizeText("  Hélène ÉLÈVE ")).toBe("helene eleve");
    expect(normalizeText("مُحَمَّد")).toBe("محمد");
    expect(normalizeText("أمين")).toBe(normalizeText("امين"));
  });

  it("finds a member by any word of their name, e-mail, skills, units or roles", () => {
    expect(memberMatches(helene, "helene", TODAY)).toBe(true);
    expect(memberMatches(helene, "demo HEL", TODAY)).toBe(true);
    expect(memberMatches(helene, "ansys", TODAY)).toBe(true);
    expect(memberMatches(helene, "journalist", TODAY)).toBe(true);
    expect(memberMatches(helene, "example.invalid", TODAY)).toBe(true);
    expect(memberMatches(helene, "helene powertrain", TODAY)).toBe(false);
    expect(memberMatches(karim, "", TODAY)).toBe(true);
  });

  it("does not find a member through a unit they have left", () => {
    expect(memberMatches(karim, "media", TODAY)).toBe(false);
  });

  it("filters by current unit and by status", () => {
    const everyone = [helene, karim];
    const ids = (filters: Parameters<typeof filterMembers>[1]) =>
      filterMembers(everyone, filters, TODAY).map((found) => found.id);
    expect(ids({ query: "", unitId: null, status: "all" })).toEqual([1, 2]);
    expect(ids({ query: "", unitId: null, status: "active" })).toEqual([1]);
    expect(ids({ query: "", unitId: null, status: "alumni" })).toEqual([2]);
    expect(ids({ query: "", unitId: media.id, status: "all" })).toEqual([1]);
    expect(ids({ query: "karim", unitId: powertrain.id, status: "all" })).toEqual([2]);
  });

  it("includes every descendant unit recursively when filtering or searching by a parent org unit", () => {
    const root = unit(10, "ENP Racing Team", { type: "root" });
    const proj = unit(11, "Project Department", { parent: 10 });
    const fs = unit(12, "Formula Student Team", { type: "fs_team", parent: 11 });
    const elec = unit(13, "Electronics", { type: "fs_department", parent: 12 });
    const rov = unit(14, "MATE ROV Team", { type: "technical_team", parent: 11 });
    const rovSw = unit(15, "ROV Software", { type: "technical_department", parent: 14 });
    const rovVision = unit(16, "ROV Vision", { type: "technical_department", parent: 15 });
    const allUnits = [root, proj, fs, elec, rov, rovSw, rovVision];

    const fsEng = member(101, "Yanir", "Louni", { memberships: [membership(elec, engineer)] });
    const rovEng = member(102, "Sami", "Rov", { memberships: [membership(rovVision, engineer)] });
    const everyone = [fsEng, rovEng];

    expect([...descendantUnitIds(allUnits, root.id)].sort((a, b) => a - b)).toEqual([10, 11, 12, 13, 14, 15, 16]);
    expect(ancestorUnitNames(allUnits, rovVision.id)).toEqual([
      "ROV Software",
      "MATE ROV Team",
      "Project Department",
      "ENP Racing Team",
    ]);

    // Filtering by ENP Racing Team returns all individuals across every child/grandchild unit
    expect(
      filterMembers(everyone, { query: "", unitId: root.id, status: "active" }, TODAY, allUnits).map((m) => m.id),
    ).toEqual([101, 102]);
    // Filtering by Formula Student Team returns only FS subtree members
    expect(
      filterMembers(everyone, { query: "", unitId: fs.id, status: "active" }, TODAY, allUnits).map((m) => m.id),
    ).toEqual([101]);
    // Filtering by MATE ROV Team returns deeply nested ROV Vision member without hardcoding
    expect(
      filterMembers(everyone, { query: "", unitId: rov.id, status: "active" }, TODAY, allUnits).map((m) => m.id),
    ).toEqual([102]);
    // Searching by parent org unit name also finds descendant members
    expect(memberMatches(rovEng, "MATE ROV", TODAY, allUnits)).toBe(true);
    expect(memberMatches(fsEng, "Formula Student", TODAY, allUnits)).toBe(true);
    expect(memberMatches(fsEng, "MATE ROV", TODAY, allUnits)).toBe(false);

    // Root unit acts as "All units" and does not exclude alumni with ended memberships
    const former = member(23, "Former", "Member", { status: "alumni", memberships: [] });
    expect(
      filterMembers([...everyone, former], { query: "", unitId: root.id, status: "alumni" }, TODAY, allUnits).map(
        (m) => m.id,
      ),
    ).toEqual([23]);
  });

  it("derives structured directory filters dynamically without hardcoding", () => {
    const root = unit(1, "ENP Racing Team", { type: "root", parent: null });
    const board = unit(2, "Board of Directors", { type: "governing_body", parent: 1 });
    const mediaDept = unit(3, "Media Department", { type: "club_department", parent: 1 });
    const projDept = unit(4, "Project Department", { type: "club_department", parent: 1 });
    const fs = unit(10, "Formula Student Team", { type: "fs_team", parent: 4 });
    const fsBoard = unit(11, "Team Board", { type: "governing_body", parent: 10 });
    const fsAero = unit(12, "Aerodynamics", { type: "fs_department", parent: 10 });
    const rov = unit(16, "MATE ROV Team", { type: "technical_team", parent: 4 });
    const rovSw = unit(17, "ROV Software", { type: "technical_department", parent: 16 });

    const filters = deriveDirectoryOrgFilters([root, board, mediaDept, projDept, fs, fsBoard, fsAero, rov, rovSw]);
    expect(filters.root?.id).toBe(1);
    expect(filters.club_departments.map((d) => d.name)).toEqual(["Media Department", "Project Department"]);
    expect(filters.club_departments.every((d) => !d.has_sub_unit_filter)).toBe(true);
    expect(filters.project_teams.map((t) => t.name)).toEqual(["Formula Student Team", "MATE ROV Team"]);
    expect(filters.project_teams[0]?.has_sub_unit_filter).toBe(true);
    expect(filters.project_teams[0]?.sub_units.map((s) => s.name)).toEqual(["Aerodynamics", "Team Board"]);
    expect(filters.project_teams[1]?.has_sub_unit_filter).toBe(true);
    expect(filters.project_teams[1]?.sub_units.map((s) => s.name)).toEqual(["ROV Software"]);
    expect(filters.role_types.map((rt) => rt.role_type)).toEqual(["member", "head_of_department", "admin"]);
    expect(filters.role_types[0]?.has_level_filter).toBe(true);
    expect(filters.role_types[0]?.levels.map((lv) => lv.member_level)).toEqual(["main", "junior"]);
    expect(filters.role_types[1]?.has_level_filter).toBe(false);
    expect(filters.role_types[2]?.has_level_filter).toBe(false);
  });

  it("evaluates unit, role_type, and member_level on the same active membership", () => {
    const root = unit(1, "ENP Racing Team", { type: "root", parent: null });
    const bureau = unit(2, "Executive Bureau", { type: "governing_body", parent: 1 });
    const fs = unit(10, "Formula Student Team", { type: "fs_team", parent: 1 });
    const aero = unit(11, "Aerodynamics", { type: "fs_department", parent: 10 });
    const units = [root, bureau, fs, aero];

    const adminRole = role(10, "Executive Bureau Member", { is_leadership: true, role_type: "admin" });
    const headRole = role(11, "Aerodynamics Lead", { is_leadership: true, role_type: "head_of_department" });
    const memberRole = role(12, "Aerodynamics Engineer", { is_leadership: false, role_type: "member" });

    // Dual-hat member: Head of Aerodynamics + Admin on Executive Bureau (outside Formula Student Team)
    const aeroHead = member(1, "Head", "Aero", {
      memberships: [membership(aero, headRole, { is_primary: true }), membership(bureau, adminRole)],
    });
    const aeroMain = member(2, "Main", "Aero", {
      memberships: [membership(aero, memberRole, { is_primary: true, member_level: "main" })],
    });
    const aeroJunior = member(3, "Junior", "Aero", {
      memberships: [membership(aero, memberRole, { is_primary: true, member_level: "junior" })],
    });
    const all = [aeroHead, aeroMain, aeroJunior];

    // Under ENP Racing Team (root), aeroHead matches admin (via Executive Bureau)
    expect(
      filterMembers(all, { query: "", unitId: root.id, roleType: "admin", status: "active" }, TODAY, units).map(
        (m) => m.id,
      ),
    ).toEqual([1]);
    // Under Aerodynamics or Formula Student Team, aeroHead is NOT an admin inside that subtree!
    expect(
      filterMembers(all, { query: "", unitId: aero.id, roleType: "admin", status: "active" }, TODAY, units).map(
        (m) => m.id,
      ),
    ).toEqual([]);
    expect(
      filterMembers(
        all,
        { query: "", unitId: aero.id, roleType: "head_of_department", status: "active" },
        TODAY,
        units,
      ).map((m) => m.id),
    ).toEqual([1]);
    // Member role type + main/junior sub-filter
    expect(
      filterMembers(all, { query: "", unitId: aero.id, roleType: "member", status: "active" }, TODAY, units).map(
        (m) => m.id,
      ),
    ).toEqual([2, 3]);
    expect(
      filterMembers(
        all,
        { query: "", unitId: aero.id, roleType: "member", memberLevel: "main", status: "active" },
        TODAY,
        units,
      ).map((m) => m.id),
    ).toEqual([2]);
    expect(
      filterMembers(
        all,
        { query: "", unitId: aero.id, roleType: "member", memberLevel: "junior", status: "active" },
        TODAY,
        units,
      ).map((m) => m.id),
    ).toEqual([3]);
  });
});

describe("unit role scopes", () => {
  it("maps Formula Student, technical project, and club units to the right role scopes", () => {
    expect(scopeOfUnit("fs_team")).toBe("fs_team");
    expect(scopeOfUnit("fs_department")).toBe("fs_team");
    expect(scopeOfUnit("technical_team")).toBe("technical_project");
    expect(scopeOfUnit("technical_department")).toBe("technical_project");
    expect(scopeOfUnit("club_department")).toBe("club");
    expect(allowedScopesOfUnit("fs_department")).toEqual(["fs_team"]);
    expect(allowedScopesOfUnit("technical_team")).toEqual(["technical_project", "club"]);
    expect(allowedScopesOfUnit("club_pole")).toEqual(["club"]);
  });
});
