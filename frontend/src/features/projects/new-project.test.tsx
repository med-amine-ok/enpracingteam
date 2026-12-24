import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMembers, fetchOrgUnits } from "@/features/members/api";
import { createProject, fetchProjectCreating, fetchProjects } from "@/features/work/api";
import { member, membership, project, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { NewProject } from "./new-project";

const router = { push: vi.fn() };

vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => router,
}));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchMembers: vi.fn(),
  fetchOrgUnits: vi.fn(),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjectCreating: vi.fn(),
  fetchProjects: vi.fn(),
  createProject: vi.fn(),
}));

const fsTeam = unit(1, "Formula Student Team", { code: "fs-team", type: "technical_team" });
const rov = unit(4, "MATE ROV Team", { code: "rov-team", type: "technical_team" });
const media = unit(6, "Media Department", { code: "dept-media", type: "club_department" });
const manager = role(20, "Project Manager", { can_be_project_manager: true, is_leadership: true });
const engineer = role(10, "Engineer", { scope: "technical" });
const fsProgram = project(10, "Formula Student 2026-2027", {
  project_type: "technical",
  hierarchy_role: "program",
  org_unit: { id: 1, code: "fs-team", name: "Formula Student Team", type: "technical_team" },
});

describe("NewProject", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchProjectCreating).mockResolvedValue({
      can_create: true,
      unit_ids: [1, 4, 6],
      can_name_manager: true,
      can_use_wizard: true,
    });
    vi.mocked(fetchProjects).mockResolvedValue([fsProgram]);
    vi.mocked(fetchOrgUnits).mockResolvedValue([fsTeam, rov, media]);
    vi.mocked(fetchMembers).mockResolvedValue([
      member(1, "Lina", "Demo", { memberships: [membership(media, manager)] }),
      member(2, "Rayan", "Demo", { memberships: [membership(fsTeam, engineer)] }),
      member(3, "Yacine", "Demo", {
        memberships: [membership(media, manager, { end_date: "2025-06-30" })],
      }),
      member(4, "Ancien", "Demo", { status: "alumni" }),
    ]);
  });

  it("creates a technical Program project, filtering units by project type dynamically", async () => {
    const user = userEvent.setup();
    vi.mocked(createProject).mockResolvedValue(
      project(12, "MATE ROV 2027", { project_type: "technical", hierarchy_role: "program" }),
    );
    renderWithProviders(<NewProject />);
    await user.type(await screen.findByLabelText("Nom du projet"), "MATE ROV 2027");
    await user.selectOptions(screen.getByLabelText("Type de projet"), "technical");
    const hierarchySelect = screen.getByLabelText("Hiérarchie");
    expect([...hierarchySelect.querySelectorAll("option")].map((o) => o.value)).toEqual(["program", "part"]);
    const unitSelect = screen.getByLabelText("Unité responsable");
    // Only non-club units are offered for Technical projects (zero hardcoding)
    expect([...unitSelect.querySelectorAll("option")].map((o) => o.textContent)).toEqual([
      "Choisir une unité",
      "Formula Student Team",
      "MATE ROV Team",
    ]);
    await user.selectOptions(unitSelect, "4");
    const managers = screen.getByLabelText("Chef de projet");
    expect([...managers.querySelectorAll("option")].map((option) => option.textContent)).toEqual([
      "Pas encore de chef de projet",
      "Lina Demo",
      "Rayan Demo",
      "Yacine Demo",
    ]);
    await user.selectOptions(managers, "1");
    await user.type(screen.getByLabelText("Préfixe des références"), "rov27");
    await user.click(screen.getByRole("button", { name: "Créer le projet" }));
    expect(createProject).toHaveBeenCalledWith({
      name: "MATE ROV 2027",
      project_type: "technical",
      hierarchy_role: "program",
      parent_project_id: null,
      related_technical_project_id: null,
      org_unit_id: 4,
      department_ids: [],
      project_manager_id: 1,
      status: "planned",
      key: "ROV27",
      start_date: null,
      end_date: null,
      description: "",
    });
    expect(router.push).toHaveBeenCalledWith("/projects/12");
  });

  it("creates a Part project linked to its parent Program and inherits its unit", async () => {
    const user = userEvent.setup();
    vi.mocked(createProject).mockResolvedValue(
      project(14, "Formula Student EV 2027", { project_type: "technical", hierarchy_role: "part" }),
    );
    renderWithProviders(<NewProject />);
    await user.type(await screen.findByLabelText("Nom du projet"), "Formula Student EV 2027");
    await user.selectOptions(screen.getByLabelText("Type de projet"), "technical");
    await user.selectOptions(screen.getByLabelText("Hiérarchie"), "part");
    await user.selectOptions(screen.getByLabelText("Programme parent"), "10");
    expect(screen.getByLabelText("Type de projet")).toHaveValue("technical");
    expect(screen.getByLabelText("Unité responsable")).toHaveValue("1");
    expect(screen.getByLabelText("Unité responsable")).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Créer le projet" }));
    expect(createProject).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "Formula Student EV 2027",
        project_type: "technical",
        hierarchy_role: "part",
        parent_project_id: 10,
        org_unit_id: 1,
      }),
    );
  });

  it("lets a club department head create a club project with hierarchy hidden (null) and optional Related To", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchProjectCreating).mockResolvedValue({
      can_create: true,
      unit_ids: [6],
      can_name_manager: false,
      can_use_wizard: false,
    });
    vi.mocked(createProject).mockResolvedValue(project(13, "Expo", { project_type: "club" }));
    renderWithProviders(<NewProject />);
    await user.type(await screen.findByLabelText("Nom du projet"), "Expo");
    expect(screen.getByLabelText("Type de projet")).toHaveValue("club");
    // Hierarchy selector is hidden for Club projects
    expect(screen.queryByLabelText("Hiérarchie")).not.toBeInTheDocument();
    const unitField = screen.getByLabelText("Unité responsable");
    expect(unitField).toHaveValue("6");
    expect([...unitField.querySelectorAll("option")].map((option) => option.value)).toEqual(["", "6"]);
    expect(screen.queryByLabelText("Chef de projet")).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Lié à (projet technique)"), "10");
    await user.click(screen.getByLabelText("MATE ROV Team"));
    await user.click(screen.getByRole("button", { name: "Créer le projet" }));
    expect(createProject).toHaveBeenCalledWith(
      expect.objectContaining({
        project_type: "club",
        hierarchy_role: null,
        parent_project_id: null,
        related_technical_project_id: 10,
        org_unit_id: 6,
        department_ids: [4],
      }),
    );
    expect(vi.mocked(createProject).mock.calls[0][0]).not.toHaveProperty("project_manager_id");
  });

  it("tells the others who creates projects", async () => {
    vi.mocked(fetchProjectCreating).mockResolvedValue({
      can_create: false,
      unit_ids: [],
      can_name_manager: false,
      can_use_wizard: false,
    });
    renderWithProviders(<NewProject />);
    expect(
      await screen.findByText("Seuls le Board, le Team Manager et les chefs d'unité créent les projets."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Créer le projet" })).not.toBeInTheDocument();
  });
});
