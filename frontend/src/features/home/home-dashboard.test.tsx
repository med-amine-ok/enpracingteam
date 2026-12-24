import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMeetings } from "@/features/meetings/api";
import { fetchTasks } from "@/features/work/api";
import { ApiError } from "@/lib/api/errors";
import { me, meeting, task } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { HomeDashboard } from "./home-dashboard";

vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchTasks: vi.fn(),
}));
vi.mock("@/features/meetings/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/meetings/api")>()),
  fetchMeetings: vi.fn(),
}));

describe("HomeDashboard", () => {
  beforeEach(() => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    vi.mocked(fetchTasks)
      .mockReset()
      .mockResolvedValue([task(1, "Boîtier et fixations", { is_overdue: true })]);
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

  it("greets the member and sums up their tasks", async () => {
    renderWithProviders(<HomeDashboard />);
    expect(await screen.findByRole("heading", { name: `Bonjour ${me().first_name}` })).toBeInTheDocument();
    expect(await screen.findByText("1 tâche en retard")).toBeInTheDocument();
    expect(fetchTasks).toHaveBeenCalledWith({ assignee: "me" });
  });

  it("says why a card could not be filled, instead of loading for ever", async () => {
    vi.mocked(fetchTasks).mockRejectedValue(new ApiError(0, ""));
    vi.mocked(fetchMeetings).mockRejectedValue(new ApiError(500, "Erreur du serveur."));
    renderWithProviders(<HomeDashboard />);
    const myTasks = screen.getByRole("heading", { name: "Mes tâches" }).closest("section")!;
    expect(await within(myTasks).findByRole("alert")).toHaveTextContent("Impossible de joindre le serveur.");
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
      ["Mes tâches", "/fr/tasks"],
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
    vi.mocked(fetchMe).mockResolvedValue(
      me({ capabilities: { ...me().capabilities, can_access_finance: true } }),
    );
    renderWithProviders(<HomeDashboard />, { locale: "ar" });
    const shortcuts = within(screen.getByRole("region", { name: "وصول سريع" }));
    expect(shortcuts.getByRole("link", { name: /^المخزون/ })).toHaveAttribute("href", "/ar/stock");
    expect(await shortcuts.findByRole("link", { name: /^المالية/ })).toHaveAttribute("href", "/ar/finance");
    expect(shortcuts.getByRole("link", { name: /^الاجتماعات/ })).toHaveAttribute("href", "/ar/meetings");
  });
});
