import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import {
  createRole,
  deleteRole,
  fetchPermissionGroups,
  fetchRoles,
  type PermissionGroup,
} from "@/features/members/api";
import { me, role } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { RolesAdmin } from "./roles-admin";

vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchRoles: vi.fn(),
  fetchPermissionGroups: vi.fn(),
  createRole: vi.fn(),
  updateRole: vi.fn(),
  deleteRole: vi.fn(),
}));

const GROUPS: PermissionGroup[] = [
  {
    id: 1,
    name: "Admins",
    category: "operational",
    description: "Full admin permissions",
    scope_summary: "Global",
    grants_django_admin_staff: true,
    permissions_count: 100,
  },
  {
    id: 2,
    name: "Department Heads",
    category: "operational",
    description: "Department head permissions",
    scope_summary: "Own Department",
    grants_django_admin_staff: true,
    permissions_count: 25,
  },
  {
    id: 3,
    name: "Ranking Admins",
    category: "ranking",
    description: "Confidential ranking access",
    scope_summary: "Isolated Ranking Schema",
    grants_django_admin_staff: false,
    permissions_count: 4,
  },
];

const SEEDED_ROLE = role(1, "Board Member", {
  code: "board-member",
  role_type: "admin",
  scope: "club",
  is_leadership: true,
  grants_executive_bureau: true,
  is_system_seeded: true,
  permission_group: { id: 1, name: "Admins", category: "operational" },
});

const CUSTOM_ROLE = role(2, "ROV Software Lead", {
  code: "rov-software-lead",
  role_type: "head_of_department",
  scope: "technical_project",
  is_leadership: true,
  grants_executive_bureau: false,
  is_system_seeded: false,
  permission_group: { id: 2, name: "Department Heads", category: "operational" },
});

describe("RolesAdmin", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchPermissionGroups).mockResolvedValue(GROUPS);
    vi.mocked(fetchRoles).mockResolvedValue([SEEDED_ROLE, CUSTOM_ROLE]);
  });

  it("refuses non-club-admins without fetching the permission groups", async () => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    renderWithProviders(<RolesAdmin />);
    expect(
      await screen.findByText(
        "Seuls les administrateurs système du club peuvent gérer les rôles et les groupes de permissions.",
      ),
    ).toBeInTheDocument();
    expect(fetchPermissionGroups).not.toHaveBeenCalled();
  });

  it("shows the predefined permission groups, filters roles, creates a role and deletes custom roles", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchMe).mockResolvedValue(
      me({
        capabilities: {
          ...me().capabilities,
          is_club_admin: true,
          is_system_admin: true,
          can_manage_roles: true,
        },
      }),
    );
    vi.mocked(createRole).mockResolvedValue(role(3, "ROV Pilot", { code: "rov-pilot", scope: "technical_project" }));
    vi.mocked(deleteRole).mockResolvedValue(undefined);

    renderWithProviders(<RolesAdmin />);
    expect(await screen.findByText("Board Member")).toBeInTheDocument();
    expect(screen.getByText("ROV Software Lead")).toBeInTheDocument();
    expect(screen.getByText("Ranking Admins")).toBeInTheDocument();

    // Filter by technical_project hides Board Member
    await user.selectOptions(screen.getByLabelText("Périmètre"), "technical_project");
    expect(screen.queryByText("Board Member")).not.toBeInTheDocument();
    expect(screen.getByText("ROV Software Lead")).toBeInTheDocument();

    // Create a new technical role
    await user.click(screen.getByRole("button", { name: "Nouveau rôle" }));
    await user.type(screen.getByLabelText("Nom du rôle"), "ROV Pilot");
    await user.click(screen.getByRole("button", { name: "Créer le rôle" }));
    expect(createRole).toHaveBeenCalledWith(
      expect.objectContaining({ name: "ROV Pilot", scope: "technical_project", grants_executive_bureau: false }),
    );

    // Safe delete custom role (seeded role has no delete button)
    await user.click(screen.getByRole("button", { name: "Supprimer" }));
    await user.click(screen.getByRole("button", { name: "Confirmer la suppression" }));
    expect(deleteRole).toHaveBeenCalledWith(2);
  });
});
