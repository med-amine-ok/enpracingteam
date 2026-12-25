import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchProject, fetchSubsystems, tickStep, updateProject, type ProjectDetail } from "@/features/work/api";
import { fetchProjectOverview, type ProjectOverview } from "@/features/workflow/api";
import { workOrder } from "@/features/workflow/orders/test-fixtures";
import { lifecycleStep, project, stepState, subsystem } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { ProjectView } from "./project-view";

let search = "";

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id: "1" }),
  useSearchParams: () => new URLSearchParams(search),
}));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => ({ push: vi.fn() }),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProject: vi.fn(),
  fetchSubsystems: vi.fn(),
  updateProject: vi.fn(),
  tickStep: vi.fn(),
}));
vi.mock("@/features/workflow/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/workflow/api")>()),
  fetchProjectOverview: vi.fn(),
}));

const ev: ProjectDetail = {
  ...project(1, "[DEMO] EV 2027", {
    deliverables_total: 10,
    deliverables_done: 3,
    deliverables_blocked: 2,
    work_progress: 45.4,
    subsystems_count: 1,
  }),
  description: "Demo data: fictitious project.",
  task_departments: [],
  related_club_projects: [],
  team: [
    {
      id: 1,
      member: { id: 4, first_name: "Nour", last_name: "Demo" },
      role: "Ergonomie",
      role_ref: null,
      scope_type: "project",
      org_unit: null,
      subsystem: null,
      is_project_manager: false,
      assigned_by: null,
      source_project: {
        id: 1,
        code: "demo-ev-2027",
        key: "DEV27",
        name: "[DEMO] EV 2027",
        project_type: "technical",
        hierarchy_role: "program",
        status: "active",
        progress: 0,
      },
      is_from_part: false,
      start_date: null,
      end_date: null,
      is_active: true,
      created_at: "2026-10-01T10:00:00Z",
      updated_at: "2026-10-01T10:00:00Z",
    },
  ],
};

const cad = lifecycleStep(2, "Conception CAD");
const battery = subsystem(2, "HV Battery & BMS", {
  steps: [stepState(lifecycleStep(1, "Étude & recherche"), { is_complete: true }), stepState(cad)],
});

const overview: ProjectOverview = {
  id: 1,
  name: "[DEMO] EV 2027",
  status: "active",
  season: 3,
  progress: 45.4,
  departments: [],
  // Whoever sees budgets receives them here too: this page never shows them.
  work_orders: [workOrder(5, "Pack batterie", { progress: 40, budget_tier: 4 })],
  can_manage: false,
};

describe("ProjectView", () => {
  beforeEach(() => {
    search = "";
    vi.mocked(fetchProject).mockReset().mockResolvedValue(ev);
    vi.mocked(fetchProjectOverview).mockReset().mockResolvedValue(overview);
    vi.mocked(fetchSubsystems).mockReset().mockResolvedValue([battery]);
  });

  it("shows the project, its progress and its work orders", async () => {
    renderWithProviders(<ProjectView />);
    expect(await screen.findByRole("heading", { level: 1, name: "[DEMO] EV 2027" })).toBeInTheDocument();
    expect(screen.getByText("Chef de projet : Lina Demo")).toBeInTheDocument();
    expect(screen.getByText("2 sept. 2026 → 14 juin 2027")).toBeInTheDocument();
    expect(screen.getByText("45 %")).toBeInTheDocument(); // the work orders' own progress, not 3 out of 10
    expect(screen.getByText("3/10 livrables validés")).toBeInTheDocument();
    expect(screen.getByText("2 bloqués")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Pack batterie" })).toHaveAttribute("href", "/fr/work/orders/5");
    expect(screen.getByRole("progressbar", { name: /Pack batterie/ })).toHaveAttribute("aria-valuenow", "40");
    expect(screen.queryByText(/budget/i)).not.toBeInTheDocument();
    expect(fetchProjectOverview).toHaveBeenCalledWith(1);
    // The project is already chosen in both forms.
    expect(screen.getByRole("link", { name: "Nouvel ordre de travail" })).toHaveAttribute(
      "href",
      "/fr/work/orders/new?project=1",
    );
    expect(screen.getByRole("link", { name: "Petit travail" })).toHaveAttribute(
      "href",
      "/fr/work/orders/small-job?project=1",
    );
  });

  it("says when the project has no work order yet", async () => {
    vi.mocked(fetchProjectOverview).mockResolvedValue({ ...overview, work_orders: [] });
    renderWithProviders(<ProjectView />);
    expect(await screen.findByText("Aucun ordre de travail dans ce projet.")).toBeInTheDocument();
  });

  it("lets its manager change its status", async () => {
    vi.mocked(updateProject).mockResolvedValue({ ...ev, status: "on_hold" });
    renderWithProviders(<ProjectView />);
    await userEvent.setup().selectOptions(await screen.findByLabelText("Statut"), "on_hold");
    expect(updateProject).toHaveBeenCalledWith(1, { status: "on_hold" });
  });

  it("lets its manager set the prefix of its task references", async () => {
    vi.mocked(updateProject).mockResolvedValue({ ...ev, key: "EV27" });
    const user = userEvent.setup();
    renderWithProviders(<ProjectView />);
    const field = await screen.findByLabelText("Préfixe des références");
    // Without a prefix, the references use P and the project's number, as the API does.
    expect(field).toHaveAttribute("placeholder", "P1");
    expect(
      screen.getByText("2 à 10 majuscules ou chiffres ; les anciennes tâches sont numérotées P1-001, …"),
    ).toBeInTheDocument();
    await user.type(field, "ev27");
    expect(
      screen.getByText("2 à 10 majuscules ou chiffres ; les anciennes tâches sont numérotées EV27-001, …"),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByText("Préfixe enregistré.")).toBeInTheDocument();
    expect(updateProject).toHaveBeenCalledWith(1, { key: "EV27" });
  });

  it("offers only what the member may do", async () => {
    vi.mocked(fetchProject).mockResolvedValue({
      ...ev,
      permissions: {
        edit: false,
        create_task: false,
        estimate_tasks: false,
        clone_blueprint: false,
        can_designate_pm: false,
      },
    });
    renderWithProviders(<ProjectView />);
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByLabelText("Statut")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Préfixe des références")).not.toBeInTheDocument();
  });

  it("ticks a step of a subsystem's lifecycle", async () => {
    vi.mocked(tickStep).mockResolvedValue(battery);
    const user = userEvent.setup();
    renderWithProviders(<ProjectView />);
    await user.click(await screen.findByRole("tab", { name: "Sous-systèmes (1)" }));
    const card = (await screen.findByRole("heading", { name: "HV Battery & BMS" })).closest("article")!;
    // Each card's status list says whose status it is.
    expect(within(card).getByRole("combobox", { name: "Statut de « HV Battery & BMS »" })).toHaveValue("active");
    await user.click(within(card).getByRole("button", { name: "2. Conception CAD: À faire" }));
    await waitFor(() => expect(tickStep).toHaveBeenCalledWith(2, 2, true));
  });

  it("opens the subsystems tab from a link (a notification about a validation)", async () => {
    search = "tab=subsystems";
    renderWithProviders(<ProjectView />);
    expect(await screen.findByRole("tab", { name: "Sous-systèmes (1)" })).toHaveAttribute("aria-selected", "true");
    expect(await screen.findByRole("heading", { name: "HV Battery & BMS" })).toBeInTheDocument();
  });

  it("shows the current team", async () => {
    const user = userEvent.setup();
    renderWithProviders(<ProjectView />);
    await user.click(await screen.findByRole("tab", { name: "Équipe" }));
    expect(await screen.findByText("Nour Demo")).toBeInTheDocument();
  });

  it("moves between tabs with the arrow keys, the other way round in Arabic", async () => {
    const user = userEvent.setup();
    const { unmount } = renderWithProviders(<ProjectView />);
    const work = await screen.findByRole("tab", { name: "Ordres de travail" });
    expect(work).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tab", { name: "Équipe" })).toHaveAttribute("tabindex", "-1");
    work.focus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Sous-systèmes (1)" })).toHaveFocus();
    expect(screen.getByRole("tab", { name: "Sous-systèmes (1)" })).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Équipe" })).toHaveFocus();
    await user.keyboard("{Home}");
    expect(screen.getByRole("tab", { name: "Ordres de travail" })).toHaveFocus();
    unmount();

    renderWithProviders(<ProjectView />, { locale: "ar" });
    const arabicWork = await screen.findByRole("tab", { name: "أوامر العمل" });
    arabicWork.focus();
    await user.keyboard("{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "الأنظمة الفرعية (1)" })).toHaveFocus();
  });
});
