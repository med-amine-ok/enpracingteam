import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchEngagementRights, fetchFollowedMembers } from "@/features/engagement/api";
import {
  deleteMember,
  fetchDirectoryOrgFilters,
  fetchMemberAdding,
  fetchMembers,
  fetchOrgUnits,
} from "@/features/members/api";
import { deriveDirectoryOrgFilters } from "@/features/members/search";
import { ApiError } from "@/lib/api/errors";
import { me, member, membership, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { Directory } from "./directory";

vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchMembers: vi.fn(),
  fetchOrgUnits: vi.fn(),
  fetchDirectoryOrgFilters: vi.fn(),
  fetchMemberAdding: vi.fn(),
  deleteMember: vi.fn(),
}));
vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/engagement/api", () => ({ fetchEngagementRights: vi.fn(), fetchFollowedMembers: vi.fn() }));

const clubRoot = unit(100, "ENP Racing Team", { code: "enp-racing-team", type: "root", parent: null });
const boardUnit = unit(101, "Board of Directors", { code: "board", type: "governing_body", parent: 100 });
const media = unit(1, "Media Department", { code: "dept-media", type: "club_department", parent: 100 });
const projectDept = unit(4, "Project Department", { code: "dept-projet", type: "club_department", parent: 100 });
const fsTeam = unit(10, "Formula Student Team", { code: "fs-team", type: "technical_team", parent: 4 });
const aero = unit(2, "Aerodynamics", { code: "fs-aerodynamics", type: "technical_department", parent: 10 });
const teamBoard = unit(17, "Team Board", { code: "fs-team-board", type: "technical_department", parent: 10 });
const rovTeam = unit(16, "MATE ROV Team", { code: "rov-team", type: "technical_team", parent: 4 });
const defaultUnits = [clubRoot, boardUnit, media, projectDept, fsTeam, aero, teamBoard, rovTeam];
const journalist = role(1, "Lead Journalist", { is_leadership: true });
const engineer = role(2, "Aerodynamics Engineer");
const teamLead = role(3, "Team Lead", { is_leadership: true });

const lina = member(1, "Lina", "Demo", {
  race_number: 16,
  phone: "0555 12 34 56",
  facebook_url: "https://www.facebook.com/lina.demo",
  memberships: [membership(media, journalist, { is_primary: true, member_level: "main" })],
});
const rayan = member(2, "Rayan", "Demo", { memberships: [membership(aero, engineer)] });
const karim = member(3, "Karim", "Demo", {
  status: "alumni",
  alumni_profile: {
    graduation_year: 2023,
    current_position: "Ingénieur essais",
    current_company: "Atelier Demo",
    linkedin_url: null,
    willing_to_mentor: true,
  },
  facebook_url: "javascript:alert(1)",
  memberships: [membership(aero, engineer)],
});

describe("Directory", () => {
  beforeEach(() => {
    vi.mocked(fetchMembers).mockResolvedValue([lina, rayan, karim]);
    vi.mocked(fetchOrgUnits).mockResolvedValue(defaultUnits);
    vi.mocked(fetchDirectoryOrgFilters).mockResolvedValue(deriveDirectoryOrgFilters(defaultUnits));
    vi.mocked(fetchMemberAdding).mockResolvedValue({
      can_add: false,
      can_manage: false,
      unit_ids: [],
      roles: [],
      positions: [],
      projects: [],
    });
    vi.mocked(fetchMe).mockResolvedValue(me()); // Lina
    vi.mocked(fetchEngagementRights).mockResolvedValue({ leads: false, sees_all: false });
    vi.mocked(fetchFollowedMembers).mockResolvedValue([]);
  });

  it("offers to add a member only to who may (club admins, department heads)", async () => {
    const first = renderWithProviders(<Directory />);
    await screen.findAllByText(/Rayan/);
    expect(screen.queryByRole("link", { name: "Ajouter un membre" })).not.toBeInTheDocument();
    first.unmount();
    vi.mocked(fetchMemberAdding).mockResolvedValue({
      can_add: true,
      can_manage: false,
      unit_ids: [2],
      roles: [engineer],
      positions: [],
      projects: [],
    });
    renderWithProviders(<Directory />);
    expect(await screen.findByRole("link", { name: "Ajouter un membre" })).toHaveAttribute("href", "/fr/directory/new");
  });

  it("lets only the club admins delete a member, after confirming, never themselves", async () => {
    const user = userEvent.setup();
    const first = renderWithProviders(<Directory />);
    await screen.findAllByText(/Rayan/);
    expect(screen.queryByRole("button", { name: "Supprimer Rayan Demo" })).not.toBeInTheDocument();
    first.unmount();
    vi.mocked(fetchMemberAdding).mockResolvedValue({
      can_add: true,
      can_manage: true,
      unit_ids: [1, 2],
      roles: [engineer],
      positions: [],
      projects: [],
    });
    vi.mocked(deleteMember).mockResolvedValue({ deleted: true });
    renderWithProviders(<Directory />);
    await user.click(await screen.findByRole("button", { name: "Supprimer Rayan Demo" }));
    expect(deleteMember).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Oui, supprimer" }));
    expect(deleteMember).toHaveBeenCalledWith(2);
    expect(screen.queryByRole("button", { name: "Supprimer Lina Demo" })).not.toBeInTheDocument(); // oneself
  });

  it("opens the full sheet of oneself and of the members one heads, not of the others", async () => {
    vi.mocked(fetchEngagementRights).mockResolvedValue({ leads: true, sees_all: false });
    vi.mocked(fetchFollowedMembers).mockResolvedValue([
      { id: 2, first_name: "Rayan", last_name: "Demo", goals: 0, volunteered: false },
    ]);
    renderWithProviders(<Directory />);
    expect(await screen.findByRole("link", { name: "Ouvrir la fiche complète de Rayan Demo" })).toHaveAttribute(
      "href",
      "/fr/members/2",
    );
    expect(screen.getByRole("link", { name: "Ouvrir la fiche complète de Lina Demo" })).toHaveAttribute(
      "href",
      "/fr/members/1",
    );
  });

  it("opens only one's own sheet for a member who heads nobody", async () => {
    renderWithProviders(<Directory />);
    expect(await screen.findByRole("link", { name: "Ouvrir la fiche complète de Lina Demo" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /fiche complète de Rayan/ })).not.toBeInTheDocument();
    expect(fetchFollowedMembers).not.toHaveBeenCalled();
  });

  it("lists active members with their primary role and unit", async () => {
    renderWithProviders(<Directory />);
    expect(await screen.findByText("2 membres")).toBeInTheDocument();
    const card = screen.getByRole("heading", { name: "Lina Demo" }).closest("li")!;
    expect(within(card).getByText("Lead Journalist")).toBeInTheDocument();
    expect(within(card).getByText("Media Department")).toBeInTheDocument();
    expect(within(card).queryByText("Appartenance principale")).not.toBeInTheDocument(); // their only one
    expect(within(card).getByText("Niveau : Principal")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Karim Demo" })).not.toBeInTheDocument();
  });

  it("shows a member's position in the club and their projects (decision D-025)", async () => {
    const board = unit(9, "Board of Directors", { code: "board", type: "governing_body" });
    const president = role(9, "President", { is_leadership: true, role_type: "admin" });
    vi.mocked(fetchMembers).mockResolvedValue([
      member(1, "Lina", "Demo", {
        memberships: [
          membership(media, journalist, { is_primary: true }),
          membership(board, president),
          membership(aero, engineer, { member_level: "junior" }),
        ],
        projects: [
          { id: 7, name: "EV 2027", project_type: "technical", hierarchy_role: "part", manages: true },
          { id: 8, name: "MATE ROV 2027", project_type: "technical", hierarchy_role: "program", manages: false },
        ],
      }),
    ]);
    renderWithProviders(<Directory />);
    const card = (await screen.findByRole("heading", { name: "Lina Demo" })).closest("li")!;
    expect(within(card).getByText("Appartenance principale")).toBeInTheDocument(); // among several
    expect(within(card).getByText("President")).toBeInTheDocument(); // the position, not "Board of Directors"
    expect(within(card).getByText("Aerodynamics")).toBeInTheDocument(); // another unit: its name
    const projects = within(card).getByRole("list", { name: "Projets de Lina Demo" });
    expect(
      within(projects)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["EV 2027· chef de projet", "MATE ROV 2027"]);
  });

  it("shows the members as driver cards in their department's livery, or as a list", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Directory />);
    const card = (await screen.findByRole("heading", { name: "Lina Demo" })).closest("li")!;
    expect(within(card).getByText("Mercedes")).toBeInTheDocument(); // the Media department's livery
    expect(within(card).getByText("Numéro", { exact: false }).parentElement).toHaveTextContent("Numéro 16");
    await user.click(screen.getByRole("button", { name: "Liste" }));
    expect(screen.getByRole("button", { name: "Liste" })).toHaveAttribute("aria-pressed", "true");
    const row = screen.getByRole("cell", { name: /Lead Journalist/ }).closest("tr")!;
    expect(within(row).getByRole("cell", { name: "16" })).toBeInTheDocument();
    expect(within(row).getByRole("link", { name: "Écrire à Lina Demo" })).toHaveAttribute(
      "href",
      "mailto:lina.demo@example.invalid",
    );
  });

  it("shows where an alumni works now, and that they mentor the team", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Directory />);
    await user.selectOptions(await screen.findByLabelText("Statut"), "alumni");
    const card = screen.getByRole("heading", { name: "Karim Demo" }).closest("li")!;
    expect(within(card).getByText("Ingénieur essais · Atelier Demo")).toBeInTheDocument();
    expect(within(card).getByText("Mentor")).toBeInTheDocument();
  });

  it("shows phone and Facebook only when the API sends them", async () => {
    renderWithProviders(<Directory />);
    await screen.findByText("2 membres");
    expect(screen.getByRole("link", { name: "Appeler Lina Demo" })).toHaveAttribute("href", "tel:0555123456");
    expect(screen.getByRole("link", { name: "Profil Facebook de Lina Demo" })).toHaveAttribute(
      "rel",
      "noopener noreferrer",
    );
    expect(screen.getByRole("link", { name: "Écrire à Rayan Demo" })).toHaveAttribute(
      "href",
      "mailto:rayan.demo@example.invalid",
    );
    expect(screen.queryByRole("link", { name: "Appeler Rayan Demo" })).not.toBeInTheDocument();
  });

  it("never turns a dangerous address into a link", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Directory />);
    await screen.findByText("2 membres");
    await user.selectOptions(screen.getByLabelText("Statut"), "all");
    expect(await screen.findByRole("heading", { name: "Karim Demo" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Profil Facebook de Karim Demo" })).not.toBeInTheDocument();
  });

  it("uses ENP Racing Team instead of 'All units' and cascades sub-unit filters for project teams", async () => {
    const user = userEvent.setup();
    const youcef = member(4, "Youcef", "Lead", {
      memberships: [membership(teamBoard, teamLead, { is_primary: true })],
    });
    const rovSw = unit(18, "ROV Software", { code: "rov-software", type: "technical_department", parent: 16 });
    const rovMember = member(5, "Nadia", "Rov", { memberships: [membership(rovSw, engineer, { is_primary: true })] });
    const allUnitsWithRovChild = [...defaultUnits, rovSw];
    vi.mocked(fetchMembers).mockResolvedValue([lina, rayan, karim, youcef, rovMember]);
    vi.mocked(fetchOrgUnits).mockResolvedValue(allUnitsWithRovChild);
    vi.mocked(fetchDirectoryOrgFilters).mockResolvedValue(deriveDirectoryOrgFilters(allUnitsWithRovChild));

    renderWithProviders(<Directory />);
    expect(await screen.findByText("4 membres")).toBeInTheDocument();

    const unitSelect = screen.getByLabelText("Unité") as HTMLSelectElement;
    const primaryOptionTexts = Array.from(unitSelect.options).map((opt) => opt.text);
    // "Toutes les unités" is removed; ENP Racing Team is default & only club departments + project teams appear.
    expect(primaryOptionTexts).not.toContain("Toutes les unités");
    expect(primaryOptionTexts).toEqual([
      "ENP Racing Team",
      "Media Department",
      "Project Department",
      "Formula Student Team",
      "MATE ROV Team",
    ]);
    expect(unitSelect.selectedOptions[0]?.text).toBe("ENP Racing Team");
    expect(screen.queryByLabelText("Sous-unité")).not.toBeInTheDocument();

    // Typing search still works
    await user.type(screen.getByLabelText("Rechercher"), "journalist");
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    await user.clear(screen.getByLabelText("Rechercher"));

    // Selecting Formula Student Team reveals the cascading Sub-unit filter with Team Board & Aerodynamics
    await user.selectOptions(unitSelect, "Formula Student Team");
    expect(await screen.findByText("2 membres")).toBeInTheDocument();
    const fsSubSelect = screen.getByLabelText("Sous-unité") as HTMLSelectElement;
    expect(Array.from(fsSubSelect.options).map((opt) => opt.text)).toEqual([
      "Tout dans Formula Student Team",
      "Aerodynamics",
      "Team Board",
    ]);

    await user.selectOptions(fsSubSelect, "Aerodynamics");
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Rayan Demo" })).toBeInTheDocument();

    await user.selectOptions(fsSubSelect, "Team Board");
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Youcef Lead" })).toBeInTheDocument();

    // Switching to MATE ROV Team dynamically swaps the Sub-unit filter to MATE ROV Team's child units
    await user.selectOptions(unitSelect, "MATE ROV Team");
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    const rovSubSelect = screen.getByLabelText("Sous-unité") as HTMLSelectElement;
    expect(Array.from(rovSubSelect.options).map((opt) => opt.text)).toEqual([
      "Tout dans MATE ROV Team",
      "ROV Software",
    ]);
    expect(screen.getByRole("heading", { name: "Nadia Rov" })).toBeInTheDocument();

    // Switching back to a club department or ENP Racing Team hides the Sub-unit filter
    await user.selectOptions(unitSelect, "Media Department");
    expect(screen.queryByLabelText("Sous-unité")).not.toBeInTheDocument();
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Lina Demo" })).toBeInTheDocument();

    await user.selectOptions(unitSelect, "ENP Racing Team");
    expect(await screen.findByText("4 membres")).toBeInTheDocument();
  });

  it("shows a disabled empty sub-unit filter for a project team that has no child units yet", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Directory />);
    await screen.findByText("2 membres");

    await user.selectOptions(screen.getByLabelText("Unité"), "MATE ROV Team");
    const subSelect = screen.getByLabelText("Sous-unité") as HTMLSelectElement;
    expect(subSelect).toBeDisabled();
    expect(subSelect.selectedOptions[0]?.text).toBe("Aucune sous-unité dans MATE ROV Team");
  });

  it("filters by role type (member, head of department, admin) and adds main/junior filter for member", async () => {
    const user = userEvent.setup();
    const headRole = role(20, "Aerodynamics Lead", { is_leadership: true, role_type: "head_of_department" });
    const adminRole = role(21, "Team Lead", { is_leadership: true, role_type: "admin" });
    const boardAdminRole = role(22, "Board Member", { is_leadership: true, role_type: "admin" });
    const mainEngineer = member(10, "Salma", "Main", {
      memberships: [membership(aero, engineer, { is_primary: true, member_level: "main" })],
    });
    const juniorEngineer = member(11, "Amine", "Junior", {
      memberships: [membership(aero, engineer, { is_primary: true, member_level: "junior" })],
    });
    // Dual-hat: Head of Media + Board Member (admin outside Formula Student Team)
    const mediaHead = member(12, "Billel", "Head", {
      memberships: [membership(media, headRole, { is_primary: true }), membership(boardUnit, boardAdminRole)],
    });
    const fsTeamLead = member(13, "Youcef", "Admin", {
      memberships: [membership(teamBoard, adminRole, { is_primary: true })],
    });
    const roster = [mainEngineer, juniorEngineer, mediaHead, fsTeamLead];
    vi.mocked(fetchMembers).mockResolvedValue(roster);
    vi.mocked(fetchDirectoryOrgFilters).mockResolvedValue(deriveDirectoryOrgFilters(defaultUnits, roster));

    renderWithProviders(<Directory />);
    expect(await screen.findByText("4 membres")).toBeInTheDocument();

    const roleSelect = screen.getByLabelText("Type de rôle") as HTMLSelectElement;
    expect(Array.from(roleSelect.options).map((o) => o.text)).toEqual([
      "Tous les types de rôle",
      "Membre",
      "Chef de département",
      "Admin",
    ]);
    // Level filter is hidden until "Membre" is chosen
    expect(screen.queryByLabelText("Niveau")).not.toBeInTheDocument();

    // Head of department -> shows only Billel Head, no Level filter
    await user.selectOptions(roleSelect, "head_of_department");
    expect(screen.queryByLabelText("Niveau")).not.toBeInTheDocument();
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Billel Head" })).toBeInTheDocument();

    // Admin under ENP Racing Team -> shows both Billel (Board) and Youcef (Team Board)
    await user.selectOptions(roleSelect, "admin");
    expect(screen.queryByLabelText("Niveau")).not.toBeInTheDocument();
    expect(await screen.findByText("2 membres")).toBeInTheDocument();

    // Admin under Formula Student Team -> shows ONLY Youcef (Team Board), NOT Billel (Board outside FS)
    await user.selectOptions(screen.getByLabelText("Unité"), "Formula Student Team");
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Youcef Admin" })).toBeInTheDocument();

    // Selecting "Membre" immediately adds the "Niveau" (Main / Junior) filter
    await user.selectOptions(roleSelect, "member");
    const levelSelect = screen.getByLabelText("Niveau") as HTMLSelectElement;
    expect(Array.from(levelSelect.options).map((o) => o.text)).toEqual(["Tous les niveaux", "Principal", "Junior"]);
    expect(await screen.findByText("2 membres")).toBeInTheDocument();

    // Main only
    await user.selectOptions(levelSelect, "main");
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Salma Main" })).toBeInTheDocument();

    // Junior only
    await user.selectOptions(levelSelect, "junior");
    expect(await screen.findByText("1 membre")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Amine Junior" })).toBeInTheDocument();

    // Switching role type back to "Tous les types de rôle" hides Niveau and resets the level filter
    await user.selectOptions(roleSelect, "");
    expect(screen.queryByLabelText("Niveau")).not.toBeInTheDocument();
    expect(await screen.findByText("3 membres")).toBeInTheDocument();
  });

  it("says when nobody matches", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Directory />);
    await screen.findByText("2 membres");
    await user.type(screen.getByLabelText("Rechercher"), "nobody");
    expect(await screen.findByText("Aucun membre ne correspond")).toBeInTheDocument();
    expect(screen.getByText("Aucun membre")).toBeInTheDocument();
  });

  it("shows the API's error with a way to try again", async () => {
    vi.mocked(fetchMembers).mockRejectedValue(new ApiError(0, ""));
    renderWithProviders(<Directory />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Impossible de joindre le serveur.");
    expect(screen.getByRole("button", { name: "Réessayer" })).toBeInTheDocument();
  });

  it("counts in Arabic with Arabic plurals and Latin digits", async () => {
    vi.mocked(fetchMembers).mockResolvedValue(
      Array.from({ length: 11 }, (_, index) => member(10 + index, `Demo${index}`, "Person")),
    );
    renderWithProviders(<Directory />, { locale: "ar" });
    expect(await screen.findByText("11 عضوًا")).toBeInTheDocument();
  });
});
