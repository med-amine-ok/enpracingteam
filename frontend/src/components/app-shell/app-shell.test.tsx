import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe, logout } from "@/features/auth/api";
import { fetchOrgUnits } from "@/features/members/api";
import { fetchReportingRights } from "@/features/team/api";
import { fetchWorkMe } from "@/features/workflow/api";
import { me, membership, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { AppShell } from "./app-shell";

const router = { replace: vi.fn() };
const address = { page: "/" };

vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn(), logout: vi.fn() }));
vi.mock("@/features/notifications/api", () => ({
  fetchUnreadCount: vi.fn().mockResolvedValue(2),
  fetchNotifications: vi.fn().mockResolvedValue([]),
  markRead: vi.fn(),
  markAllRead: vi.fn(),
}));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchOrgUnits: vi.fn(),
}));
vi.mock("@/features/team/api", () => ({ fetchReportingRights: vi.fn() }));
vi.mock("@/features/workflow/api", () => ({ fetchWorkMe: vi.fn() }));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => router,
  usePathname: () => address.page,
}));

const UNITS = [
  unit(2, "Executive Bureau", { code: "executive-bureau" }),
  unit(3, "Operations & Partnerships Department", { code: "dept-operations" }),
  unit(12, "Câblage", { code: "ops-cabling", parent: 3 }),
];

function renderShell() {
  return renderWithProviders(
    <AppShell>
      <p>Contenu de la page</p>
    </AppShell>,
  );
}

describe("AppShell", () => {
  beforeEach(() => {
    router.replace.mockReset();
    vi.mocked(fetchMe).mockReset().mockResolvedValue(me());
    vi.mocked(fetchReportingRights).mockReset().mockResolvedValue({ dashboard: false, reports: false });
    vi.mocked(fetchWorkMe).mockReset().mockResolvedValue({
      is_head: false,
      headed_department_ids: [],
      is_club_admin: false,
      sets_budgets: false,
      current_season: null,
    });
    vi.mocked(fetchOrgUnits).mockReset().mockResolvedValue(UNITS);
    address.page = "/";
  });

  it("shows the member's own car in the top bar of the home page, the section's elsewhere", async () => {
    const cable = unit(12, "Câblage", { code: "ops-cabling", parent: 3 });
    vi.mocked(fetchMe).mockResolvedValue(me({ memberships: [membership(cable, role(1, "Member"))] }));
    const home = renderShell();
    const bar = () => screen.getByRole("banner");
    // A team wears the livery of the department above it.
    await waitFor(() => expect(within(bar()).getByText("Alpine")).toBeInTheDocument());
    expect(bar().querySelector("img[src*='alpine-car']")).not.toBeNull();
    home.unmount();

    address.page = "/meetings";
    renderShell();
    expect(await within(bar()).findByText("McLaren")).toBeInTheDocument();
    expect(within(bar()).queryByText("Alpine")).not.toBeInTheDocument();
  });

  it("shows no car on the home page before the member's is known, then the Ferrari to the Bureau", async () => {
    let answer: (units: typeof UNITS) => void = () => undefined;
    vi.mocked(fetchOrgUnits).mockReturnValue(new Promise((resolve) => (answer = resolve)));
    vi.mocked(fetchMe).mockResolvedValue(me({ memberships: [membership(UNITS[0], role(1, "President"))] }));
    renderShell();
    await screen.findByRole("button", { name: /^Notifications/ });
    expect(screen.getByRole("banner").querySelector("img[src*='-car']")).toBeNull();
    answer(UNITS);
    expect(await within(screen.getByRole("banner")).findByText("Ferrari")).toBeInTheDocument();
  });

  it("shows the dashboard in the menu only to who may see it", async () => {
    renderShell();
    expect(await screen.findByRole("link", { name: "Réunions" })).toHaveAttribute("href", "/fr/meetings");
    expect(screen.queryByRole("link", { name: "Tableau de bord" })).not.toBeInTheDocument();
  });

  it("leads the Team Manager, the bureau and the leaders to the dashboard", async () => {
    vi.mocked(fetchReportingRights).mockResolvedValue({ dashboard: true, reports: true });
    address.page = "/team/reports";
    renderShell();
    const link = await screen.findByRole("link", { name: "Tableau de bord" });
    expect(link).toHaveAttribute("href", "/fr/team");
    expect(link).toHaveAttribute("aria-current", "page");
  });

  it("marks the section of the page in the menu and the top bar", async () => {
    address.page = "/projects/12";
    renderShell();
    expect(await screen.findByRole("link", { name: "Projets" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Accueil" })).not.toHaveAttribute("aria-current");
    expect(within(screen.getByRole("banner")).getByText("Projets")).toBeInTheDocument();
  });

  it("counts a member's sheet in the directory", async () => {
    address.page = "/members/4";
    renderShell();
    expect(await screen.findByRole("link", { name: "Annuaire" })).toHaveAttribute("aria-current", "page");
    expect(within(screen.getByRole("banner")).getByText("Annuaire")).toBeInTheDocument();
  });

  it("has the work orders, and no Tasks entry", async () => {
    address.page = "/work/orders/7";
    renderShell();
    expect(await screen.findByRole("link", { name: "Ordres de travail" })).toHaveAttribute("aria-current", "page");
    expect(screen.queryByRole("link", { name: "Tâches" })).not.toBeInTheDocument();
  });

  it("leaves the menu and the top bar off a printed page", async () => {
    renderShell();
    const menu = await screen.findByRole("link", { name: "Réunions" });
    expect(menu.closest(".print-hidden")).not.toBeNull();
    expect(screen.getByRole("banner")).toHaveClass("print-hidden");
    expect(screen.getByRole("main").closest(".print-hidden")).toBeNull();
  });

  it("shows the notification bell once the member is known", async () => {
    renderShell();
    expect(await screen.findByRole("button", { name: "Notifications : 2 non lues" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Notifications" })).toHaveAttribute("href", "/fr/notifications");
  });

  it("leads to the purchases, and marks them as the current section", async () => {
    address.page = "/purchasing/requests/7";
    renderShell();
    const link = await screen.findByRole("link", { name: "Achats" });
    expect(link).toHaveAttribute("href", "/fr/purchasing");
    expect(link).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Stock" })).toHaveAttribute("href", "/fr/stock");
  });

  it("sends members without a session to the login page, then back to the page with its parameters", async () => {
    vi.mocked(fetchMe).mockResolvedValue(null);
    window.history.replaceState(null, "", "/fr/work/orders/small-job?project=3");
    renderShell();
    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith({
        pathname: "/login",
        query: { next: "/work/orders/small-job?project=3" },
      }),
    );
  });

  it("sends them to the login page alone from the home page", async () => {
    vi.mocked(fetchMe).mockResolvedValue(null);
    window.history.replaceState(null, "", "/fr");
    renderShell();
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
  });

  it("forgets the member's cached data on logout, so the next member never sees it", async () => {
    vi.mocked(logout).mockResolvedValue(undefined);
    const user = userEvent.setup();
    const { queryClient } = renderShell();
    queryClient.setQueryData(["projects"], ["projet de Lina"]);
    await user.click(await screen.findByRole("button", { name: "Se déconnecter" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    expect(queryClient.getQueryData(["projects"])).toBeUndefined();
  });

  it("hides ranking, scoring, and finance from ordinary members under Option B, and routes config-only admins to /scoring/formulas", async () => {
    const { unmount } = renderShell();
    await screen.findByRole("link", { name: "Réunions" });
    // Option B & SEC-C08: ordinary members never see Ranking, Scoring, or Finance links in the sidebar.
    expect(screen.queryByRole("link", { name: "Évaluation mensuelle" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Notation saison (FCSS)" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Finance" })).not.toBeInTheDocument();
    unmount();

    // Visiting /ranking directly as an ordinary member masks the top breadcrumb as Home (Option B stealth).
    address.page = "/ranking";
    const { unmount: unmountStealth } = renderShell();
    await screen.findByRole("link", { name: "Réunions" });
    expect(screen.getByRole("banner")).not.toHaveTextContent(/Évaluation mensuelle|Classement|Ranking/i);
    unmountStealth();
    address.page = "/";

    // Authorized Team Manager / Ranking Config admin sees their respective workspaces.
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
            is_ranking_config_admin: true,
            is_ranking_publish_admin: false,
            team_ranking_unit_ids: [10],
          },
        },
      }),
    );
    vi.mocked(fetchWorkMe).mockResolvedValue({
      is_head: false,
      headed_department_ids: [],
      is_club_admin: false,
      sets_budgets: false,
      scoring: { admin: false, config: true, publish: false },
      current_season: null,
    });
    renderShell();
    expect(await screen.findByRole("link", { name: "Évaluation mensuelle" })).toHaveAttribute("href", "/fr/ranking");
    expect(screen.getByRole("link", { name: "Finance" })).toHaveAttribute("href", "/fr/finance");
    expect(await screen.findByRole("link", { name: "Notation saison (FCSS)" })).toHaveAttribute(
      "href",
      "/fr/scoring/formulas",
    );
  });
});
