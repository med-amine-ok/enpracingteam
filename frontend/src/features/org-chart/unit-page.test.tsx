import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import {
  fetchMembers,
  fetchOrgUnitProjectStructure,
  fetchOrgUnits,
  type OrgUnitProjectStructure,
} from "@/features/members/api";
import { fetchProjects } from "@/features/work/api";
import { me, member, membership, project, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { UnitPage } from "./unit-page";

let id = "2";

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id }),
}));
vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/members/api", () => ({
  fetchMembers: vi.fn(),
  fetchOrgUnits: vi.fn(),
  fetchOrgUnitProjectStructure: vi.fn(),
  createOrgUnit: vi.fn(),
  updateOrgUnit: vi.fn(),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
}));

const root = unit(1, "ENP Racing Team", { code: "enp-racing-team", type: "root" });
const media = unit(2, "Media", {
  code: "dept-media",
  parent: 1,
  description: "Photos, vidéos et articles de l'équipe.",
});
const photo = unit(3, "Photo", { code: "media-photo", parent: 2, type: "club_pole" });
const head = role(1, "Chef du département", { is_leadership: true });
const reporter = role(2, "Photographe");

beforeEach(() => {
  id = "2";
  vi.mocked(fetchMe).mockResolvedValue(me());
  vi.mocked(fetchOrgUnits).mockResolvedValue([root, media, photo]);
  vi.mocked(fetchMembers).mockResolvedValue([
    member(1, "Adam", "Demo", { memberships: [membership(media, head, { member_level: "main" })] }),
    member(2, "Ines", "Demo", { memberships: [membership(photo, reporter, { member_level: "main" })] }),
    member(3, "Nour", "Demo", { memberships: [membership(media, reporter, { member_level: "junior" })] }),
  ]);
  vi.mocked(fetchProjects).mockResolvedValue([
    project(9, "Affiches du salon", { org_unit: { id: 3, code: "media-photo", name: "Photo", type: "club_pole" } }),
    project(10, "[DEMO] EV 2027"),
  ]);
});

describe("UnitPage", () => {
  it("shows a department in its livery: what it does, its head, its members, projects and units", async () => {
    renderWithProviders(<UnitPage />);
    expect(await screen.findByRole("heading", { level: 1, name: "Media" })).toBeInTheDocument();
    expect(screen.getByText("Département du club · Mercedes")).toBeInTheDocument();
    expect(screen.getByText("Photos, vidéos et articles de l'équipe.")).toBeInTheDocument();
    const heads = screen.getByRole("heading", { level: 2, name: "Chefs" }).closest("section")!;
    expect(within(heads).getByText("Adam Demo")).toBeInTheDocument();
    expect(within(heads).getByText("Chef du département")).toBeInTheDocument();
    const main = screen.getByRole("region", { name: "Principaux" });
    expect(within(main).getByText("Ines Demo")).toBeInTheDocument();
    expect(within(main).getByText("Photo")).toBeInTheDocument(); // the unit below, named
    expect(within(screen.getByRole("region", { name: "Juniors" })).getByText("Nour Demo")).toBeInTheDocument();
    const projects = await screen.findByRole("link", { name: /Affiches du salon/ });
    expect(projects).toHaveAttribute("href", "/fr/projects/9");
    expect(screen.queryByRole("link", { name: /EV 2027/ })).not.toBeInTheDocument(); // another unit's
    expect(screen.getByRole("link", { name: /^Photo/ })).toHaveAttribute("href", "/fr/org-chart/3");
  });

  it("says when the unit does not exist", async () => {
    id = "99";
    renderWithProviders(<UnitPage />);
    expect(await screen.findByText("Cette unité n'existe pas ou n'est plus active.")).toBeInTheDocument();
  });

  it("renders the project-centric hierarchy (EV/IC split, PM, Team Board, depts/heads, subsystems main/junior) for Project Department", async () => {
    const projectDept = unit(4, "Project Department", { code: "dept-projet", parent: 1 });
    vi.mocked(fetchOrgUnits).mockResolvedValue([root, media, photo, projectDept]);
    const structure: OrgUnitProjectStructure = {
      org_unit: { id: 4, code: "dept-projet", name: "Project Department", type: "club_department" },
      department_heads: [
        {
          id: 6,
          first_name: "Youcef",
          last_name: "Bengoumida",
          role_code: "project-manager",
          role_name: "Project Manager",
        },
      ],
      programs: [
        {
          id: 1,
          code: "fs-2027",
          name: "Formula Student 2026-2027",
          project_type: "technical",
          hierarchy_role: "program",
          status: "active",
          health: "on_track",
          org_unit: { id: 10, code: "fs-team", name: "Formula Student Team", type: "technical_team" },
          project_manager: {
            id: 6,
            first_name: "Youcef",
            last_name: "Bengoumida",
            role_code: "team-lead",
            role_name: "Team Lead",
          },
          team_board: [
            { id: 6, first_name: "Youcef", last_name: "Bengoumida", role_code: "team-lead", role_name: "Team Lead" },
            {
              id: 9,
              first_name: "Aimen Hocine",
              last_name: "Hamour",
              role_code: "chief-engineer",
              role_name: "Chief Engineer",
            },
            {
              id: 10,
              first_name: "Zahreddine",
              last_name: "Sebaa",
              role_code: "manufacturing-workshop-lead",
              role_name: "Manufacturing & Workshop Lead",
            },
            { id: 11, first_name: "Imane", last_name: "Lounis", role_code: "team-manager", role_name: "Team Manager" },
          ],
          departments: [],
          parts: [
            {
              id: 3,
              code: "ev-2027",
              name: "Formula Student EV 2027",
              project_type: "technical",
              hierarchy_role: "part",
              status: "active",
              health: "on_track",
              org_unit: { id: 10, code: "fs-team", name: "Formula Student Team", type: "technical_team" },
              project_manager: {
                id: 6,
                first_name: "Youcef",
                last_name: "Bengoumida",
                role_code: "team-lead",
                role_name: "Team Lead",
              },
              team_board: [
                {
                  id: 6,
                  first_name: "Youcef",
                  last_name: "Bengoumida",
                  role_code: "team-lead",
                  role_name: "Team Lead",
                },
                {
                  id: 9,
                  first_name: "Aimen Hocine",
                  last_name: "Hamour",
                  role_code: "chief-engineer",
                  role_name: "Chief Engineer",
                },
                {
                  id: 10,
                  first_name: "Zahreddine",
                  last_name: "Sebaa",
                  role_code: "manufacturing-workshop-lead",
                  role_name: "Manufacturing & Workshop Lead",
                },
                {
                  id: 11,
                  first_name: "Imane",
                  last_name: "Lounis",
                  role_code: "team-manager",
                  role_name: "Team Manager",
                },
              ],
              departments: [
                {
                  id: 15,
                  code: "fs-electronics",
                  name: "Electronics",
                  type: "technical_department",
                  heads: [
                    {
                      id: 16,
                      first_name: "Ibrahim",
                      last_name: "Khial",
                      role_code: "electronics-lead-engineer",
                      role_name: "Electronics Lead Engineer",
                    },
                  ],
                  subsystems: [
                    {
                      id: 17,
                      code: "ev-hv-system",
                      name: "HV System",
                      status: "active",
                      main_members: [],
                      junior_members: [],
                      children: [
                        {
                          id: 19,
                          code: "ev-hv-motors-data",
                          name: "HV Motors & Motor Data",
                          status: "active",
                          main_members: [
                            {
                              id: 58,
                              first_name: "Yanir Iskandar",
                              last_name: "Louni",
                              role_code: "electronics-engineer",
                              role_name: "Electronics Engineer",
                            },
                          ],
                          junior_members: [
                            {
                              id: 69,
                              first_name: "Mohamed Islam",
                              last_name: "Amrouche",
                              role_code: "fs-member",
                              role_name: "Member",
                            },
                          ],
                        },
                      ],
                    },
                  ],
                  unassigned_main_members: [],
                  unassigned_junior_members: [],
                },
              ],
            },
            {
              id: 2,
              code: "ic-2027",
              name: "Formula Student IC 2027",
              project_type: "technical",
              hierarchy_role: "part",
              status: "active",
              health: "on_track",
              org_unit: { id: 10, code: "fs-team", name: "Formula Student Team", type: "technical_team" },
              project_manager: {
                id: 6,
                first_name: "Youcef",
                last_name: "Bengoumida",
                role_code: "team-lead",
                role_name: "Team Lead",
              },
              team_board: [
                {
                  id: 6,
                  first_name: "Youcef",
                  last_name: "Bengoumida",
                  role_code: "team-lead",
                  role_name: "Team Lead",
                },
                {
                  id: 9,
                  first_name: "Aimen Hocine",
                  last_name: "Hamour",
                  role_code: "chief-engineer",
                  role_name: "Chief Engineer",
                },
                {
                  id: 10,
                  first_name: "Zahreddine",
                  last_name: "Sebaa",
                  role_code: "manufacturing-workshop-lead",
                  role_name: "Manufacturing & Workshop Lead",
                },
                {
                  id: 11,
                  first_name: "Imane",
                  last_name: "Lounis",
                  role_code: "team-manager",
                  role_name: "Team Manager",
                },
              ],
              departments: [
                {
                  id: 11,
                  code: "fs-suspension-steering",
                  name: "Suspension & Steering",
                  type: "technical_department",
                  heads: [
                    {
                      id: 12,
                      first_name: "Chakib",
                      last_name: "Tetbirt",
                      role_code: "suspension-steering-lead-engineer",
                      role_name: "Suspension & Steering Lead Engineer",
                    },
                  ],
                  subsystems: [
                    {
                      id: 1,
                      code: "ic-steering",
                      name: "Steering System",
                      status: "active",
                      main_members: [
                        {
                          id: 39,
                          first_name: "Abdelmadjid",
                          last_name: "Ouldali",
                          role_code: "suspension-steering-engineer",
                          role_name: "Suspension & Steering Engineer",
                        },
                      ],
                      junior_members: [],
                      children: [],
                    },
                  ],
                  unassigned_main_members: [],
                  unassigned_junior_members: [
                    { id: 42, first_name: "Lamia", last_name: "Beddek", role_code: "fs-member", role_name: "Member" },
                  ],
                },
              ],
            },
          ],
        },
        {
          id: 4,
          code: "rov-2027",
          name: "MATE ROV Pioneer 2027",
          project_type: "technical",
          hierarchy_role: "program",
          status: "planned",
          health: "planning",
          org_unit: { id: 16, code: "rov-team", name: "MATE ROV Team", type: "technical_team" },
          project_manager: {
            id: 6,
            first_name: "Youcef",
            last_name: "Bengoumida",
            role_code: "project-manager",
            role_name: "Project Manager",
          },
          team_board: [],
          departments: [],
          parts: [],
        },
      ],
    };
    vi.mocked(fetchOrgUnitProjectStructure).mockResolvedValue(structure);

    id = "4";
    const user = userEvent.setup();
    renderWithProviders(<UnitPage />);

    expect(await screen.findByRole("heading", { level: 1, name: "Project Department" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /Formula Student 2026-2027/ })).toBeInTheDocument();

    // First split project (EV) opens by default; IC and MATE ROV start cleanly collapsed.
    const evArticle = screen.getByRole("article", { name: "Formula Student EV 2027" });
    const icArticle = screen.getByRole("article", { name: "Formula Student IC 2027" });

    // EV: PM (Team Lead), Team Board (4 members), Electronics head, nested HV System -> HV Motors (Main + Junior)
    expect(within(evArticle).getByRole("region", { name: "Chef de projet (Team Lead)" })).toHaveTextContent(
      "Youcef Bengoumida",
    );
    const evBoard = within(evArticle).getByRole("region", { name: "Team Board" });
    expect(within(evBoard).getByText("Aimen Hocine Hamour")).toBeInTheDocument();
    expect(within(evBoard).getByText("Zahreddine Sebaa")).toBeInTheDocument();
    expect(within(evBoard).getByText("Imane Lounis")).toBeInTheDocument();
    expect(within(evArticle).getByText("Ibrahim Khial")).toBeInTheDocument();
    expect(within(evArticle).getByRole("link", { name: "HV System" })).toBeInTheDocument();
    expect(within(evArticle).getByRole("link", { name: "HV Motors & Motor Data" })).toBeInTheDocument();
    expect(within(evArticle).getByText("Yanir Iskandar Louni")).toBeInTheDocument();
    expect(within(evArticle).getByText("Mohamed Islam Amrouche")).toBeInTheDocument();

    // IC starts collapsed until opened
    expect(within(icArticle).queryByText("Chakib Tetbirt")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Déplier Formula Student IC 2027" }));
    expect(within(icArticle).getByText("Chakib Tetbirt")).toBeInTheDocument();
    expect(within(icArticle).getByText("Abdelmadjid Ouldali")).toBeInTheDocument();
    expect(within(icArticle).getByText("Lamia Beddek")).toBeInTheDocument();

    // Closing EV hides its details cleanly
    await user.click(screen.getByRole("button", { name: "Replier Formula Student EV 2027" }));
    expect(within(evArticle).queryByText("Ibrahim Khial")).not.toBeInTheDocument();

    // Expand all opens both EV and IC again
    await user.click(screen.getByRole("button", { name: "Tout déplier" }));
    expect(within(evArticle).getByText("Ibrahim Khial")).toBeInTheDocument();
    expect(within(icArticle).getByText("Chakib Tetbirt")).toBeInTheDocument();

    // Self-contained Technical Program MATE ROV (0 Parts) is visible and toggleable under programs
    const rovArticle = screen.getByRole("article", { name: "MATE ROV Pioneer 2027" });
    expect(rovArticle).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Déplier MATE ROV Pioneer 2027" }));
    expect(within(rovArticle).getByRole("region", { name: "Chef de projet (Team Lead)" })).toHaveTextContent(
      "Youcef Bengoumida",
    );

    // Old flat "Membres (N)" card is NOT rendered on Project Department
    expect(screen.queryByRole("heading", { level: 2, name: /^Membres/ })).not.toBeInTheDocument();
  });
});
