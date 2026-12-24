import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMembers, fetchOrgUnits, fetchRoles } from "@/features/members/api";
import { addProjectMember, removeProjectMember, updateProjectMember, type ProjectDetail } from "@/features/work/api";
import { me, member, project, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { ProjectTeamPanel } from "./project-team-panel";

vi.mock("@/features/auth/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/auth/api")>()),
  fetchMe: vi.fn(),
}));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchMembers: vi.fn(),
  fetchOrgUnits: vi.fn(),
  fetchRoles: vi.fn(),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  addProjectMember: vi.fn(),
  updateProjectMember: vi.fn(),
  removeProjectMember: vi.fn(),
}));

const baseProject: ProjectDetail = {
  ...project(10, "Formula Student EV 2027", { can_manage_team: true, hierarchy_role: "part" }),
  task_departments: [],
  related_club_projects: [],
  team: [
    {
      id: 1,
      member: { id: 1, first_name: "Lina", last_name: "Demo" },
      role: "Team Lead",
      role_ref: null,
      scope_type: "project",
      org_unit: null,
      subsystem: null,
      is_project_manager: true,
      assigned_by: null,
      source_project: {
        id: 10,
        code: "ev-2027",
        key: "EV27",
        name: "Formula Student EV 2027",
        project_type: "technical",
        hierarchy_role: "part",
        status: "active",
        progress: 0,
      },
      is_from_part: false,
      start_date: "2026-10-01",
      end_date: null,
      is_active: true,
      created_at: "2026-10-01T10:00:00Z",
      updated_at: "2026-10-01T10:00:00Z",
    },
    {
      id: 2,
      member: { id: 2, first_name: "Rayan", last_name: "Demo" },
      role: "Electronics Engineer",
      role_ref: null,
      scope_type: "department",
      org_unit: { id: 3, code: "fs-electronics", name: "Electronics", type: "technical_department" },
      subsystem: null,
      is_project_manager: false,
      assigned_by: null,
      source_project: {
        id: 10,
        code: "ev-2027",
        key: "EV27",
        name: "Formula Student EV 2027",
        project_type: "technical",
        hierarchy_role: "part",
        status: "active",
        progress: 0,
      },
      is_from_part: false,
      start_date: "2026-10-01",
      end_date: null,
      is_active: true,
      created_at: "2026-10-01T10:00:00Z",
      updated_at: "2026-10-01T10:00:00Z",
    },
  ],
};

describe("ProjectTeamPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchMe).mockResolvedValue(
      me({ capabilities: { ...me().capabilities, is_club_admin: true, is_system_admin: true } }),
    );
    vi.mocked(fetchMembers).mockResolvedValue([
      member(1, "Lina", "Demo"),
      member(2, "Rayan", "Demo"),
      member(3, "Sara", "Demo"),
    ]);
    vi.mocked(fetchOrgUnits).mockResolvedValue([unit(3, "Electronics", { type: "technical_department" })]);
    vi.mocked(fetchRoles).mockResolvedValue([role(5, "Engineer")]);
    vi.mocked(addProjectMember).mockResolvedValue(baseProject.team[1]);
    vi.mocked(updateProjectMember).mockResolvedValue({ ...baseProject.team[1], is_project_manager: true });
    vi.mocked(removeProjectMember).mockResolvedValue(undefined);
  });

  it("renders scoped team members and lets club admins add, promote PM, and remove", async () => {
    const user = userEvent.setup();
    renderWithProviders(<ProjectTeamPanel project={baseProject} />);

    expect(await screen.findByText("Lina Demo")).toBeInTheDocument();
    expect(screen.getByText("Rayan Demo")).toBeInTheDocument();
    expect(screen.getByText("Electronics")).toBeInTheDocument();

    // Promote Rayan atomically to PM
    await user.click(await screen.findByRole("button", { name: "Nommer CP" }));
    await waitFor(() =>
      expect(updateProjectMember).toHaveBeenCalledWith(10, 2, {
        is_project_manager: true,
        replace_project_manager: true,
      }),
    );

    // Soft-remove Rayan
    await user.click(screen.getByRole("button", { name: "Retirer" }));
    await waitFor(() => expect(removeProjectMember).toHaveBeenCalledWith(10, 2));

    // Open Add Member form and add Sara scoped to Electronics
    await user.click(screen.getByRole("button", { name: "Ajouter un membre à l'équipe" }));
    await user.selectOptions(screen.getByLabelText("Membre"), "3");
    await user.selectOptions(screen.getByLabelText("Périmètre"), "department");
    await user.selectOptions(screen.getByLabelText("Unité ciblée"), "3");
    await user.selectOptions(screen.getByLabelText("Rôle du catalogue (facultatif)"), "5");
    await user.click(screen.getByRole("button", { name: "Ajouter à l'équipe" }));
    await waitFor(() =>
      expect(addProjectMember).toHaveBeenCalledWith(10, {
        member_id: 3,
        scope_type: "department",
        org_unit_id: 3,
        role_ref_id: 5,
        role: "",
        is_project_manager: false,
        replace_project_manager: false,
        is_active: true,
      }),
    );
  });

  it("shows Part badge and read-only Manage link for rolled-up Part team rows on a Program", async () => {
    const programProject: ProjectDetail = {
      ...baseProject,
      id: 1,
      name: "Formula Student 2026-2027",
      hierarchy_role: "program",
      team: [
        {
          ...baseProject.team[1],
          is_from_part: true,
          source_project: {
            id: 10,
            code: "ev-2027",
            key: "EV27",
            name: "Formula Student EV 2027",
            project_type: "technical",
            hierarchy_role: "part",
            status: "active",
            progress: 0,
          },
        },
      ],
    };
    renderWithProviders(<ProjectTeamPanel project={programProject} />);
    expect(await screen.findByText("Volet · Formula Student EV 2027")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Gérer sur Formula Student EV 2027" })).toHaveAttribute(
      "href",
      "/fr/projects/10?tab=team",
    );
    expect(screen.queryByRole("button", { name: "Retirer" })).not.toBeInTheDocument();
  });
});
