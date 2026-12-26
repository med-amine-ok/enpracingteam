import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchProjectCreating, fetchProjects } from "@/features/work/api";
import { project } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { ProjectsList } from "./projects-list";

vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
  fetchProjectCreating: vi.fn(),
}));

const ev = project(1, "[DEMO] EV 2027", {
  project_type: "technical",
  hierarchy_role: "part",
  deliverables_total: 10,
  deliverables_done: 3,
  deliverables_blocked: 2,
  work_progress: 30,
  subsystems_count: 6,
});
const ic = project(2, "[DEMO] IC 2027", {
  project_type: "technical",
  hierarchy_role: "part",
  status: "planned",
  project_manager: null,
});
const club = project(3, "ENP Open Day", {
  project_type: "club",
  hierarchy_role: null,
  org_unit: { id: 6, code: "dept-media", name: "Media Department", type: "club_department" },
});
const program = project(4, "Formula Student 2026-2027", {
  project_type: "technical",
  hierarchy_role: "program",
});

describe("ProjectsList", () => {
  beforeEach(() => {
    vi.mocked(fetchProjects).mockReset().mockResolvedValue([ev, ic]);
    vi.mocked(fetchProjectCreating).mockResolvedValue({
      can_create: false,
      unit_ids: [],
      can_name_manager: false,
      can_use_wizard: false,
    });
  });

  it("offers one way to create a project, to those who may (decision D-025)", async () => {
    const { unmount } = renderWithProviders(<ProjectsList />);
    await screen.findByRole("link", { name: /\[DEMO\] EV 2027/ });
    expect(screen.queryByRole("link", { name: "Nouveau projet" })).not.toBeInTheDocument();
    unmount();
    vi.mocked(fetchProjectCreating).mockResolvedValue({
      can_create: true,
      unit_ids: [1, 2, 3],
      can_name_manager: true,
      can_use_wizard: true,
    });
    renderWithProviders(<ProjectsList />);
    expect(await screen.findByRole("link", { name: "Nouveau projet" })).toHaveAttribute("href", "/fr/projects/wizard");
  });

  it("shows each project with its progress", async () => {
    renderWithProviders(<ProjectsList />);
    const card = await screen.findByRole("link", { name: /\[DEMO\] EV 2027/ });
    expect(card).toHaveAttribute("href", "/fr/projects/1");
    expect(within(card).getByText("3/10 livrables validés")).toBeInTheDocument();
    expect(within(card).getByText("2 bloqués")).toBeInTheDocument();
    expect(within(card).getByText("6 sous-systèmes")).toBeInTheDocument();
    expect(within(card).getByRole("progressbar")).toHaveAttribute("aria-valuenow", "30");
    // A project may have no manager yet.
    expect(
      within(screen.getByRole("link", { name: /\[DEMO\] IC 2027/ })).getByText("Sans chef de projet"),
    ).toBeInTheDocument();
  });

  it("shows on each card the unit in charge, and the program of a Part", async () => {
    vi.mocked(fetchProjects).mockResolvedValue([
      { ...ev, parent_project: { ...program.org_unit, ...program, id: 4 } as never },
      club,
    ]);
    renderWithProviders(<ProjectsList />);
    const card = await screen.findByRole("link", { name: /\[DEMO\] EV 2027/ });
    expect(within(card).getByText("Formula Student Team")).toBeInTheDocument();
    expect(within(card).getByText("Volet de Formula Student 2026-2027")).toBeInTheDocument();
    expect(
      within(screen.getByRole("link", { name: /ENP Open Day/ })).getByText("Media Department"),
    ).toBeInTheDocument();
  });

  it("shows my projects, or the projects in one state", async () => {
    vi.mocked(fetchProjects).mockResolvedValue([
      { ...ev, health: "at_risk" },
      { ...ic, health: "planning" },
    ]);
    const user = userEvent.setup();
    renderWithProviders(<ProjectsList />);
    const card = await screen.findByRole("link", { name: /\[DEMO\] EV 2027/ });
    expect(within(card).getByText("À risque")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mes projets" }));
    await waitFor(() => expect(fetchProjects).toHaveBeenLastCalledWith({ mine: true }));
    const states = screen.getByRole("group", { name: "État des projets" });
    await user.click(within(states).getByRole("button", { name: "En préparation" }));
    expect(screen.queryByRole("link", { name: /\[DEMO\] EV 2027/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /\[DEMO\] IC 2027/ })).toBeInTheDocument();
    expect(within(states).getByRole("button", { name: "En préparation" })).toHaveAttribute("aria-pressed", "true");
  });

  it("draws the roadmap: each project between its dates, with its progress, and the ones without dates", async () => {
    vi.mocked(fetchProjects).mockResolvedValue([ev, { ...ic, start_date: null, end_date: null }]);
    const user = userEvent.setup();
    renderWithProviders(<ProjectsList />);
    await screen.findByRole("link", { name: /\[DEMO\] EV 2027/ });
    await user.click(screen.getByRole("button", { name: "Feuille de route" }));
    expect(
      screen.getByRole("img", {
        name: "[DEMO] EV 2027 : du 2 sept. 2026 au 14 juin 2027, avancement 30 %",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "[DEMO] EV 2027" })).toHaveAttribute("href", "/fr/projects/1");
    expect(screen.getByText("Sans dates (absents de la frise) : [DEMO] IC 2027")).toBeInTheDocument();
  });

  it("filters by project type and hierarchy and renders the Projects table with Type and Hierarchy columns", async () => {
    vi.mocked(fetchProjects).mockResolvedValue([program, ev, club]);
    const user = userEvent.setup();
    renderWithProviders(<ProjectsList />);
    await screen.findByRole("link", { name: /Formula Student 2026-2027/ });

    // Filter by Type = Club
    await user.selectOptions(screen.getByLabelText("Type de projet"), "club");
    expect(screen.getByRole("link", { name: /ENP Open Day/ })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Formula Student 2026-2027/ })).not.toBeInTheDocument();

    // Reset Type and filter by Hierarchy = Program
    await user.selectOptions(screen.getByLabelText("Type de projet"), "");
    await user.selectOptions(screen.getByLabelText("Hiérarchie"), "program");
    expect(screen.getByRole("link", { name: /Formula Student 2026-2027/ })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /\[DEMO\] EV 2027/ })).not.toBeInTheDocument();

    // Switch to Table view and verify explicit Project Type & Hierarchy columns
    await user.selectOptions(screen.getByLabelText("Hiérarchie"), "");
    await user.click(screen.getByRole("button", { name: "Tableau" }));
    expect(screen.getByRole("columnheader", { name: "Type de projet" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Hiérarchie" })).toBeInTheDocument();
    const progRow = screen.getByRole("link", { name: "Formula Student 2026-2027" }).closest("tr")!;
    expect(within(progRow).getByText("Technique")).toBeInTheDocument();
    expect(within(progRow).getByText("Programme")).toBeInTheDocument();
    const clubRow = screen.getByRole("link", { name: "ENP Open Day" }).closest("tr")!;
    expect(within(clubRow).getByText("Club")).toBeInTheDocument();
    expect(within(clubRow).getByText("—")).toBeInTheDocument();
  });

  it("says when there is no project", async () => {
    vi.mocked(fetchProjects).mockResolvedValue([]);
    renderWithProviders(<ProjectsList />);
    expect(await screen.findByText("Aucun projet.")).toBeInTheDocument();
  });
});
