import { describe, expect, it } from "vitest";
import { liveryKeyOfUnit, liveryOfMemberships, mainMembership, type UnitInTree } from "./livery";

const UNITS: UnitInTree[] = [
  { id: 1, code: "enp-racing-team", parent: null },
  { id: 2, code: "dept-media", parent: 1 },
  { id: 3, code: "media-photo", parent: 2 }, // added later by an admin
  { id: 4, code: "media-photo-drones", parent: 3 },
  { id: 5, code: "executive-bureau", parent: 1 },
  { id: 6, code: "dept-projet", parent: 1 },
  { id: 7, code: "fs-team", parent: 6 },
  { id: 8, code: "fs-electronics", parent: 7 },
];

describe("liveryKeyOfUnit", () => {
  it("gives a department its team, and climbs the tree dynamically for technical teams and departments", () => {
    expect(liveryKeyOfUnit("dept-media")).toBe("medias");
    expect(liveryKeyOfUnit("fs-electronics", UNITS)).toBe("projet");
    expect(liveryKeyOfUnit("fs-team", UNITS)).toBe("projet");
    expect(liveryKeyOfUnit("executive-bureau")).toBe("team");
    expect(liveryKeyOfUnit(null)).toBe("team");
  });

  it("gives a unit added under a department that department's livery, once the org units are known", () => {
    expect(liveryKeyOfUnit("media-photo")).toBe("team"); // its code alone says nothing
    expect(liveryKeyOfUnit("media-photo", UNITS)).toBe("medias");
    expect(liveryKeyOfUnit("media-photo-drones", UNITS)).toBe("medias");
    expect(liveryKeyOfUnit("executive-bureau", UNITS)).toBe("team");
  });
});

describe("mainMembership", () => {
  it("is the main one among those of today, else the first of them", () => {
    const over = { is_primary: true, end_date: "2026-01-01", org_unit: { code: "dept-projet" } };
    const media = { org_unit: { code: "dept-media" } };
    const main = { is_primary: true, start_date: "2026-01-01", org_unit: { code: "dept-operations" } };
    expect(mainMembership([over, media, main], "2026-10-23")).toBe(main);
    expect(mainMembership([over, media], "2026-10-23")).toBe(media);
    expect(mainMembership([over], "2026-10-23")).toBeUndefined();
  });
});

describe("liveryOfMemberships", () => {
  const media = { code: "dept-media" };
  const operations = { code: "dept-operations" };

  it("takes the main current membership, also one ending later, never one already over or not begun", () => {
    const today = "2026-10-23";
    expect(
      liveryOfMemberships(
        [
          { is_primary: true, start_date: "2025-09-01", end_date: "2026-06-30", org_unit: operations }, // over
          { is_primary: false, start_date: "2025-09-01", end_date: "2027-06-30", org_unit: media }, // ends later
        ],
        today,
      ).team,
    ).toBe("Mercedes");
    expect(
      liveryOfMemberships([{ is_primary: true, start_date: "2026-11-01", end_date: null, org_unit: operations }], today)
        .team,
    ).toBe("ENP Racing"); // not begun yet
  });
});
