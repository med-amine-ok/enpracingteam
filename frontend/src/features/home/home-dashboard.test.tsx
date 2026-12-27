import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMeetings } from "@/features/meetings/api";
import { fetchOrgUnits } from "@/features/members/api";
import { fetchProjects } from "@/features/work/api";
import { fetchWorkDashboard } from "@/features/workflow/api";
import { dashboard, deliverable } from "@/features/workflow/hub/hub-fixtures";
import { ApiError } from "@/lib/api/errors";
import { me, meeting, membership, project, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { HomeDashboard } from "./home-dashboard";

vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchOrgUnits: vi.fn(),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
}));
vi.mock("@/features/workflow/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/workflow/api")>()),
  fetchWorkDashboard: vi.fn(),
}));
vi.mock("@/features/meetings/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/meetings/api")>()),
  fetchMeetings: vi.fn(),
}));

/** The viewer's work: one deliverable late, one blocked, one without a deadline. */
function myWork() {
  const data = dashboard();
  data.member.cards = { ...data.member.cards, active: 3, overdue: 1 };
  data.member.deliverables = [
    deliverable(1, "Banc d'essai", { effective_deadline: null, original_deadline: null }),
    deliverable(2, "Câbler le BMS", { execution_state: "fully_blocked" }),
    deliverable(3, "Boîtier et fixations", { effective_deadline: "2026-01-10", original_deadline: "2026-01-05" }),
  ];
  return data;
}

describe("HomeDashboard", () => {
  beforeEach(() => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    vi.mocked(fetchOrgUnits).mockReset().mockResolvedValue([]);
    vi.mocked(fetchWorkDashboard).mockReset().mockResolvedValue(myWork());
    vi.mocked(fetchProjects).mockReset().mockResolvedValue([]);
    vi.mocked(fetchMeetings)
      .mockReset()
      .mockResolvedValue([
        meeting(4, "Séance annulée", { status: "cancelled" }),
        meeting(5, "Point électronique", { is_mandatory: true }),
      ]);
  });

  it("shows the next session, mandatory or not, never a cancelled one", async () => {
    renderWithProviders(<HomeDashboard />);
    const next = (await screen.findByText("Point électronique")).closest("a")!;
    expect(next).toHaveAttribute("href", "/fr/meetings/5");
    expect(next).toHaveTextContent("Obligatoire");
    expect(screen.queryByText("Séance annulée")).not.toBeInTheDocument();
    expect(fetchMeetings).toHaveBeenCalledWith("upcoming");
  });

  it("greets the member and sums up the deliverables assigned to them", async () => {
    renderWithProviders(<HomeDashboard />);
    expect(await screen.findByRole("heading", { name: `Bonjour ${me().first_name}` })).toBeInTheDocument();
    expect(await screen.findByText("1 livrable en retard")).toBeInTheDocument();
    const mine = within(screen.getByRole("heading", { name: "Mes livrables" }).closest("section")!);
    expect(mine.getByRole("link", { name: "Ouvrir mon travail" })).toHaveAttribute("href", "/fr/work/my");
    // The nearest deadline first, the one without a deadline last.
    expect(mine.getAllByRole("listitem").map((row) => within(row).getByRole("link").getAttribute("href"))).toEqual([
      "/fr/work/deliverables/3",
      "/fr/work/deliverables/2",
      "/fr/work/deliverables/1",
    ]);
    expect(mine.getByText("Monoplace 2027", { selector: "a[href$='/3'] bdi" })).toBeInTheDocument();
    expect(screen.getByText("Livrables ouverts").closest("a")).toHaveTextContent("3");
    expect(screen.getByText("Bloqués").closest("a")).toHaveTextContent("1");
  });

  it("says in words which deliverables are late, and gives their whole deadline", async () => {
    renderWithProviders(<HomeDashboard />);
    const late = await screen.findByRole("link", { name: /Boîtier et fixations/ });
    expect(late).toHaveTextContent("En retard");
    expect(late).toHaveTextContent("10 janvier 2026");
    expect(screen.getByRole("link", { name: /Banc d'essai/ })).not.toHaveTextContent("En retard");
  });

  it("puts the member in front of the car of their department, whose unit it names", async () => {
    const operations = unit(3, "Operations & Partnerships Department", { code: "dept-operations" });
    vi.mocked(fetchOrgUnits).mockResolvedValue([operations]);
    vi.mocked(fetchMe).mockResolvedValue(me({ memberships: [membership(operations, role(1, "Member"))] }));
    const { container } = renderWithProviders(<HomeDashboard />);
    expect(await screen.findByText("Operations & Partnerships Department")).toBeInTheDocument();
    expect(container.querySelector("img[src*='alpine-car']")).not.toBeNull();
    expect(container.querySelector("img[src*='ferrari-car']")).toBeNull();
  });

  it("averages the progress of the active projects that have work planned", async () => {
    vi.mocked(fetchProjects).mockResolvedValue([
      project(1, "EV 2027", { status: "active", work_progress: 40 }),
      project(2, "IC 2027", { status: "active", work_progress: 80 }),
      project(3, "Nothing planned", { status: "active", work_progress: null }),
      project(4, "Finished", { status: "completed", work_progress: 100 }),
    ]);
    renderWithProviders(<HomeDashboard />);
    expect(await screen.findByText("60%")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Avancement de IC 2027" })).toHaveAttribute("aria-valuenow", "80");
  });

  it("says why a card could not be filled, instead of loading for ever", async () => {
    vi.mocked(fetchWorkDashboard).mockRejectedValue(new ApiError(0, ""));
    vi.mocked(fetchMeetings).mockRejectedValue(new ApiError(500, "Erreur du serveur."));
    renderWithProviders(<HomeDashboard />);
    const mine = screen.getByRole("heading", { name: "Mes livrables" }).closest("section")!;
    expect(await within(mine).findByRole("alert")).toHaveTextContent("Impossible de joindre le serveur.");
    const next = screen.getByRole("heading", { name: "Prochaine séance" }).closest("section")!;
    expect(await within(next).findByRole("alert")).toHaveTextContent("Erreur du serveur.");
  });

  it("has a shortcut to every module allowed for the viewer (hides Ranking & Finance from regular members under Option B)", async () => {
    const { unmount } = renderWithProviders(<HomeDashboard />);
    await screen.findByRole("heading", { name: `Bonjour ${me().first_name}` });
    const shortcuts = within(screen.getByRole("region", { name: "Accès rapide" }));
    for (const [title, href] of [
      ["Mon profil", "/fr/profile"],
      ["Annuaire", "/fr/directory"],
      ["Organigramme", "/fr/org-chart"],
      ["Projets", "/fr/projects"],
      ["Mon travail", "/fr/work/my"],
      ["Réunions", "/fr/meetings"],
      ["Documents", "/fr/documents"],
      ["Atelier", "/fr/workshop"],
      ["Avertissements", "/fr/discipline"],
      ["Engagement", "/fr/engagement"],
      ["Assistant", "/fr/assistant"],
      ["Achats", "/fr/purchasing"],
      ["Stock", "/fr/stock"],
      ["Notifications", "/fr/notifications"],
    ]) {
      expect(shortcuts.getByRole("link", { name: new RegExp(`^${title}`) })).toHaveAttribute("href", href);
    }
    expect(shortcuts.queryByRole("link", { name: /tâches$/ })).not.toBeInTheDocument();
    expect(shortcuts.queryByRole("link", { name: /^Classement/ })).not.toBeInTheDocument();
    expect(shortcuts.queryByRole("link", { name: /^Finance/ })).not.toBeInTheDocument();
    unmount();

    // Authorized member with Finance & Ranking capabilities sees both shortcuts too.
    vi.mocked(fetchMe).mockResolvedValue(
      me({
        capabilities: {
          ...me().capabilities,
          can_access_finance: true,
          ranking: {
            can_access_monthly: true,
            can_publish_monthly: true,
            can_manage_quality_inputs: true,
            is_ranking_admin: false,
            is_ranking_config_admin: false,
            is_ranking_publish_admin: false,
            team_ranking_unit_ids: [10],
          },
        },
      }),
    );
    renderWithProviders(<HomeDashboard />);
    const authShortcuts = within(screen.getByRole("region", { name: "Accès rapide" }));
    expect(await authShortcuts.findByRole("link", { name: /^Classement/ })).toHaveAttribute("href", "/fr/ranking");
    expect(authShortcuts.getByRole("link", { name: /^Finance/ })).toHaveAttribute("href", "/fr/finance");
  });

  it("announces no module to come any more: all are built (22/10/2026)", () => {
    renderWithProviders(<HomeDashboard />);
    expect(screen.queryByText("Bientôt dans l'ERP")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^Assistant/ })).toHaveAttribute("href", "/fr/assistant");
  });

  it("speaks Arabic too", async () => {
    vi.mocked(fetchMe).mockResolvedValue(me({ capabilities: { ...me().capabilities, can_access_finance: true } }));
    renderWithProviders(<HomeDashboard />, { locale: "ar" });
    const shortcuts = within(screen.getByRole("region", { name: "وصول سريع" }));
    expect(shortcuts.getByRole("link", { name: /^المخزون/ })).toHaveAttribute("href", "/ar/stock");
    expect(await shortcuts.findByRole("link", { name: /^المالية/ })).toHaveAttribute("href", "/ar/finance");
    expect(shortcuts.getByRole("link", { name: /^الاجتماعات/ })).toHaveAttribute("href", "/ar/meetings");
  });
});
