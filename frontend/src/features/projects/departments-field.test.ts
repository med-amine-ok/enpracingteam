import { expect, it } from "vitest";
import { unit } from "@/test/fixtures";
import { programDepartmentChoices } from "./departments-field";

it("offers a technical project the departments of its Program, and those already chosen", () => {
  const units = [
    unit(1, "Season 2027", { type: "technical_team" }),
    unit(2, "Team Board", { type: "technical_department", parent: 1 }),
    unit(3, "Battery", { type: "technical_department", parent: 1 }),
    unit(4, "Season 2026", { type: "technical_team" }),
    unit(5, "Team Board", { type: "technical_department", parent: 4 }),
    unit(6, "Media"),
  ];
  const ids = (chosen: number[]) => programDepartmentChoices(units, 1, chosen).map((row) => row.id);
  expect(ids([2])).toEqual([3, 2]);
  expect(ids([6])).toEqual([3, 6, 2]);
});
