import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { createOrgUnit, fetchMembers, fetchOrgUnits } from "@/features/members/api";
import { me, member, membership, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { OrgChart } from "./org-chart";

vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/members/api", () => ({
  fetchMembers: vi.fn(),
  fetchOrgUnits: vi.fn(),
  createOrgUnit: vi.fn(),
  updateOrgUnit: vi.fn(),
}));

const team = unit(1, "ENP Racing Team", { type: "root" });
const aero = unit(2, "Aerodynamics", { type: "technical_department", parent: 1 });
const board = unit(3, "Board of Directors", { type: "governing_body", parent: 1 });
const lead = role(1, "Aerodynamics Lead Engineer", { is_leadership: true });
const engineer = role(2, "Aerodynamics Engineer");
const boardMember = role(3, "Board Member", { is_leadership: true });

describe("OrgChart", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchMe).mockResolvedValue(me());
    vi.mocked(fetchOrgUnits).mockResolvedValue([team, aero, board]);
    vi.mocked(fetchMembers).mockResolvedValue([
      member(1, "Amel", "Demo", { memberships: [membership(aero, lead)] }),
      member(2, "Nour", "Demo", { memberships: [membership(aero, engineer)] }),
      member(3, "Sara", "Demo", { memberships: [membership(board, boardMember)] }),
    ]);
  });

  it("shows each unit with its type, its size and its leaders", async () => {
    renderWithProviders(<OrgChart />);
    expect(await screen.findByRole("heading", { name: "Aerodynamics" })).toBeInTheDocument();
    expect(screen.getByText("Département de projet technique")).toBeInTheDocument();
    expect(screen.getByText("3 membres")).toBeInTheDocument(); // the whole team
    expect(screen.getByText("2 membres")).toBeInTheDocument(); // aerodynamics
    expect(screen.getAllByRole("list", { name: "Responsables" })[1]).toHaveTextContent("Amel Demo");
    expect(screen.queryByText("Nour Demo")).not.toBeInTheDocument();
  });

  it("shows each department as a team in its livery, leading to its branch", async () => {
    const media = unit(4, "Media Department", { type: "club_department", parent: 1, code: "dept-media" });
    vi.mocked(fetchOrgUnits).mockResolvedValue([team, aero, board, media]);
    renderWithProviders(<OrgChart />);
    const teams = await screen.findByRole("region", { name: "Écuries départementales" });
    const card = within(teams).getByRole("link", { name: /Media Department/ });
    expect(card).toHaveAttribute("href", "/fr/org-chart/4");
    expect(card).toHaveTextContent("Mercedes");
  });

  it("writes on a department's card who heads it and how many they are", async () => {
    const media = unit(4, "Media Department", { type: "club_department", parent: 1, code: "dept-media" });
    const head = role(4, "Head of Media", { is_leadership: true });
    vi.mocked(fetchOrgUnits).mockResolvedValue([team, media]);
    vi.mocked(fetchMembers).mockResolvedValue([member(4, "Adam", "Demo", { memberships: [membership(media, head)] })]);
    renderWithProviders(<OrgChart />);
    const card = await screen.findByRole("link", { name: /Mercedes/ });
    expect(card).toHaveTextContent("Adam Demo");
    expect(card).toHaveTextContent(/1Membre$/);
  });

  it("puts each unit under its parent, for the eye and for the headings", async () => {
    const electronics = unit(5, "Electronics", { type: "technical_department", parent: 6 });
    const fsTeam = unit(6, "Formula Student Team", { type: "technical_team", parent: 1 });
    vi.mocked(fetchOrgUnits).mockResolvedValue([team, electronics, fsTeam]);
    renderWithProviders(<OrgChart />);
    expect(await screen.findByRole("heading", { level: 2, name: "ENP Racing Team" })).toBeInTheDocument();
    const branch = screen.getByRole("heading", { level: 3, name: "Formula Student Team" }).closest("li")!;
    expect(within(branch).getByRole("heading", { level: 4, name: "Electronics" })).toBeInTheDocument();
  });

  it("opens and closes the list of the other members on both parent and child units", async () => {
    const user = userEvent.setup();
    renderWithProviders(<OrgChart />);
    // Parent unit (ENP Racing Team) expands to show all 3 individuals from its child units.
    const rootToggle = await screen.findByRole("button", { name: "Voir les membres (3)" });
    await user.click(rootToggle);
    expect(screen.getByText("Nour Demo")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Masquer les membres" }));
    expect(screen.queryByText("Nour Demo")).not.toBeInTheDocument();

    // Leaf unit (Aerodynamics) expands its non-leader member.
    const aeroToggle = screen.getByRole("button", { name: "Voir les autres membres (1)" });
    expect(aeroToggle).toHaveAttribute("aria-expanded", "false");
    await user.click(aeroToggle);
    expect(aeroToggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Nour Demo")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Masquer les membres" }));
    expect(screen.queryByText("Nour Demo")).not.toBeInTheDocument();
  });

  it("does not repeat a leaf unit whose members are all direct leaders", async () => {
    renderWithProviders(<OrgChart />);
    expect(await screen.findByRole("heading", { name: "Board of Directors" })).toBeInTheDocument();
    // ENP Racing Team (3 from children) + Aerodynamics (1 non-leader), NEVER Board of Directors (all direct leaders).
    expect(screen.getAllByRole("button", { name: /Voir/ })).toHaveLength(2);
  });

  it("lets club admins create a technical team unit from the org chart", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchMe).mockResolvedValue(
      me({
        capabilities: {
          ...me().capabilities,
          is_club_admin: true,
          is_system_admin: true,
          can_manage_org_units: true,
        },
      }),
    );
    vi.mocked(createOrgUnit).mockResolvedValue(
      unit(9, "Drone Team", { code: "drone-team", short_name: "DRN", type: "technical_team" }),
    );
    renderWithProviders(<OrgChart />);
    await user.click(await screen.findByRole("button", { name: "Nouvelle unité" }));
    await user.type(screen.getByLabelText("Nom de l’unité"), "Drone Team");
    await user.type(screen.getByLabelText("Abréviation (optionnel)"), "DRN");
    await user.selectOptions(screen.getByLabelText("Type d’unité"), "technical_team");
    await user.click(screen.getByRole("button", { name: "Créer l’unité" }));
    expect(createOrgUnit).toHaveBeenCalledWith(
      expect.objectContaining({ name: "Drone Team", short_name: "DRN", type: "technical_team" }),
    );
  });
});
