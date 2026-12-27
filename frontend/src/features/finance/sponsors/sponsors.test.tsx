import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMembers } from "@/features/members/api";
import { fetchProjects } from "@/features/work/api";
import { ApiError } from "@/lib/api/errors";
import { me, member, project } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { fetchFinanceSummary, type FinanceSummary } from "../api";
import {
  addAgreement,
  changeSponsor,
  changeSponsorPack,
  createSponsor,
  createSponsorPack,
  deleteSponsor,
  deleteSponsorPack,
  exportSponsors,
  fetchCandidates,
  fetchSponsor,
  fetchSponsorPacks,
  fetchSponsors,
  fetchSponsorSummary,
  linkToSponsor,
  type Sponsorship,
  type SponsorshipDetail,
  type SponsorshipSummary,
} from "./api";
import { ProjectSponsors } from "./project-sponsors";
import { SponsorView } from "./sponsor-view";
import { SponsorsPage } from "./sponsors-page";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id: "1" }),
}));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => router,
}));
vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchMembers: vi.fn(),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
}));
vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  fetchFinanceSummary: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  fetchSponsors: vi.fn(),
  fetchSponsorSummary: vi.fn(),
  fetchSponsor: vi.fn(),
  createSponsor: vi.fn(),
  changeSponsor: vi.fn(),
  deleteSponsor: vi.fn(),
  exportSponsors: vi.fn(),
  fetchSponsorPacks: vi.fn(),
  changeSponsorPack: vi.fn(),
  createSponsorPack: vi.fn(),
  deleteSponsorPack: vi.fn(),
  addAgreement: vi.fn(),
  fetchCandidates: vi.fn(),
  linkToSponsor: vi.fn(),
}));

const RIGHTS: FinanceSummary = {
  fiscal_year: "2026-2027",
  can_manage: false,
  can_see_all: true,
  can_see_budgets: true,
  can_see_plan: true,
  can_see_sponsors: true,
  can_manage_sponsors: true,
  budgets: 0,
  over_budget: 0,
  to_impute: null,
};

const STEEL: Sponsorship = {
  id: 1,
  sponsor_name: "Aciéries Exemple",
  types: ["finances", "material"],
  pack: "V8",
  status: "confirmed",
  amount: "300000.00",
  in_kind_description: "Tubes acier",
  estimated_value: "50000.00",
  currency: "DZD",
  total_value: "350000.00",
  contact_name: "Samir Contact",
  contact_email: "samir@example.invalid",
  contact_phone: "0550 00 00 00",
  managed_by: { id: 9, first_name: "Mehdi", last_name: "Demo" },
  managed_by_name: "",
  projects: [],
  notes: "Logo sur l'aileron",
  confirmed_at: "2026-10-05",
  agreement_ends_at: "2027-01-10",
  next_follow_up_at: null,
  ends_soon: true,
  follow_up_due: false,
  created_at: "2026-09-20T10:00:00Z",
  updated_at: "2026-10-05T10:00:00Z",
  permissions: { edit: true, see_amounts: true },
};
const CLOUD: Sponsorship = {
  ...STEEL,
  id: 2,
  sponsor_name: "Logiciels Exemple",
  types: ["software"],
  pack: null,
  status: "negotiating",
  amount: null,
  in_kind_description: "3 licences",
  estimated_value: "1200.00",
  currency: "EUR",
  total_value: "1200.00",
  managed_by: null,
  managed_by_name: "Ancien Président",
  confirmed_at: null,
  agreement_ends_at: null,
  ends_soon: false,
  follow_up_due: true,
};
const DETAIL: SponsorshipDetail = {
  ...STEEL,
  projects: [{ id: 4, name: "EV 2027" }] as SponsorshipDetail["projects"],
  agreements: [],
  equipment: [],
  stock_entries: [],
  budget_lines: [],
};

const DINARS = { currency: "DZD", agreed: "350000.00", in_hand: "0.00", expected: "0.00" } as const;
const EUROS = { currency: "EUR", agreed: "0.00", in_hand: "0.00", expected: "1200.00" } as const;
const TOTALS: SponsorshipSummary = {
  can_manage: true,
  count: 2,
  agreed_count: 1,
  by_status: { confirmed: 1, negotiating: 1, declined: 0 },
  amounts: [DINARS, EUROS],
  by_pack: [
    { pack: "I4", count: 0, amounts: [] },
    { pack: "V8", count: 1, amounts: [DINARS] },
    { pack: null, count: 1, amounts: [EUROS] },
  ],
  by_type: [
    { type: "finances", count: 1, amounts: [{ ...DINARS, agreed: "300000.00" }] },
    { type: "several", count: 0, amounts: [{ ...DINARS, agreed: "50000.00" }] },
  ],
};

const pack = (code: string, canDelete = false) => ({
  id: code.length,
  code,
  minimum_value: null,
  currency: "DZD" as const,
  benefits: "",
  notes: "",
  updated_at: "2026-10-05T10:00:00Z",
  can_delete: canDelete,
});
const listOf = (results: Sponsorship[], count = results.length) => ({ count, next: null, previous: null, results });
/** The query of the last page asked for. */
const asked = () => vi.mocked(fetchSponsors).mock.lastCall?.[0];

beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  vi.mocked(fetchMe).mockResolvedValue(me({ capabilities: { ...me().capabilities, can_access_finance: true } }));
  vi.mocked(fetchFinanceSummary).mockResolvedValue(RIGHTS);
  vi.mocked(fetchSponsors).mockResolvedValue(listOf([STEEL, CLOUD]));
  vi.mocked(fetchSponsorSummary).mockResolvedValue(TOTALS);
  vi.mocked(fetchSponsorPacks).mockResolvedValue([pack("I4")]);
  vi.mocked(fetchSponsor).mockResolvedValue(DETAIL);
  vi.mocked(fetchCandidates).mockResolvedValue([]);
  vi.mocked(fetchMembers).mockResolvedValue([member(9, "Mehdi", "Demo")]);
  vi.mocked(fetchProjects).mockResolvedValue([project(4, "EV 2027")]);
});

describe("SponsorsPage", () => {
  it("shows one sponsor per line, with its contact and its value in its currency", async () => {
    renderWithProviders(<SponsorsPage />);
    const table = await screen.findByRole("table", { name: "Sponsors" });
    const row = within(table).getByRole("row", { name: /Aciéries Exemple/ });
    for (const text of ["Confirmé", "Finances, Matériel", "V8", "300 000 DA", "Tubes acier", "350 000 DA"]) {
      expect(within(row).getByText(text)).toBeInTheDocument();
    }
    for (const text of [
      "dont 50 000 DA estimés",
      "Samir Contact",
      "0550 00 00 00",
      "Mehdi Demo",
      "Accord à renouveler",
    ]) {
      expect(within(row).getByText(text)).toBeInTheDocument();
    }
    expect(within(row).getByRole("link", { name: "Aciéries Exemple" })).toHaveAttribute(
      "href",
      "/fr/finance/sponsors/1",
    );
    const other = within(table).getByRole("row", { name: /Logiciels Exemple/ });
    expect(other).toHaveTextContent("1 200 €");
    expect(other).toHaveTextContent("Ancien Président");
    expect(other).toHaveTextContent("À relancer");
  });

  it("searches, filters, sorts and turns the pages on the server", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchSponsors).mockResolvedValue(listOf([STEEL, CLOUD], 30));
    renderWithProviders(<SponsorsPage />);
    expect(await screen.findByText("1 à 25 sur 30 sponsors")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Suivant" }));
    await waitFor(() => expect(asked()).toEqual({ ordering: "sponsor_name", page: 2 }));
    // A filter goes back to the first page.
    await user.selectOptions(screen.getByRole("combobox", { name: "Pack" }), "V8");
    await waitFor(() => expect(asked()).toEqual({ ordering: "sponsor_name", page: 1, pack: "V8" }));
    expect(vi.mocked(fetchSponsorSummary).mock.lastCall?.[0]).toEqual({ pack: "V8" }); // the totals follow
    await user.click(screen.getByRole("button", { name: "Valeur totale" }));
    await waitFor(() => expect(asked()?.ordering).toBe("-value"));
    expect(screen.getByRole("columnheader", { name: "Valeur totale" })).toHaveAttribute("aria-sort", "descending");
    await user.type(screen.getByRole("searchbox", { name: "Rechercher" }), "acier");
    await waitFor(() => expect(asked()?.search).toBe("acier"));
    await user.click(screen.getByRole("button", { name: "Exporter en Excel" }));
    expect(exportSponsors).toHaveBeenCalledWith(
      { pack: "V8", search: "acier", ordering: "-value" },
      "fr",
      expect.stringMatching(/^sponsors-.+\.xlsx$/),
    );
  });

  it("finds the search again when coming back from a sponsor", async () => {
    const user = userEvent.setup();
    const first = renderWithProviders(<SponsorsPage />);
    await user.selectOptions(await screen.findByRole("combobox", { name: "Statut" }), "confirmed");
    await waitFor(() => expect(asked()?.status).toBe("confirmed"));
    first.unmount();
    renderWithProviders(<SponsorsPage />);
    expect(await screen.findByRole("combobox", { name: "Statut" })).toHaveValue("confirmed");
  });

  it("gives the totals by pack and by type, the currencies apart", async () => {
    renderWithProviders(<SponsorsPage />);
    const packs = await screen.findByRole("table", { name: "Totaux par pack" });
    expect(within(packs).getByRole("row", { name: /^V8/ })).toHaveTextContent("V81350 000 DA——");
    expect(within(packs).getByRole("row", { name: /^Sans pack/ })).toHaveTextContent("1 200 €");
    const types = screen.getByRole("table", { name: "Totaux par type" });
    expect(within(types).getByRole("row", { name: /^Plusieurs types à la fois/ })).toHaveTextContent("50 000 DA");
    expect(screen.getByText(/est compté dans chacun ; sa valeur, une seule fois/)).toBeInTheDocument();
  });

  it("adds a sponsor: the amounts asked for follow what it offers", async () => {
    const user = userEvent.setup();
    vi.mocked(createSponsor).mockResolvedValue(DETAIL);
    renderWithProviders(<SponsorsPage />);
    await user.click(await screen.findByRole("button", { name: "Ajouter un sponsor" }));
    await user.type(screen.getByRole("textbox", { name: "Nom de l'entreprise" }), "Pneus Exemple");
    expect(screen.queryByRole("spinbutton", { name: "Montant d'argent" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: "Matériel" }));
    expect(screen.queryByRole("spinbutton", { name: "Montant d'argent" })).not.toBeInTheDocument();
    await user.type(screen.getByRole("spinbutton", { name: "Valeur estimée du reste" }), "80000");
    await user.type(screen.getByRole("textbox", { name: "Soutien offert" }), "Pneus slicks");
    await user.selectOptions(screen.getByRole("combobox", { name: "Responsable" }), "Une personne hors de l'ERP…");
    expect(screen.getByRole("button", { name: "Ajouter le sponsor" })).toBeDisabled(); // its name is missing
    await user.type(screen.getByRole("textbox", { name: "Nom de cette personne" }), "Karima");
    await user.selectOptions(screen.getByRole("combobox", { name: "Projets soutenus" }), "EV 2027");
    await user.click(screen.getByRole("button", { name: "Ajouter le sponsor" }));
    expect(createSponsor).toHaveBeenCalledWith({
      sponsor_name: "Pneus Exemple",
      status: "prospect",
      pack: null,
      types: ["material"],
      amount: null,
      in_kind_description: "Pneus slicks",
      estimated_value: "80000",
      currency: "DZD",
      contact_name: "",
      contact_phone: "",
      contact_email: "",
      agreement_ends_at: null,
      next_follow_up_at: null,
      project_ids: [4],
      notes: "",
      managed_by_name: "Karima",
    });
  });

  it("fills a pack and leaves empty what is not known", async () => {
    const user = userEvent.setup();
    renderWithProviders(<SponsorsPage />);
    expect(await screen.findByText("Pas encore renseigné.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Modifier le pack I4" }));
    await user.type(screen.getByRole("textbox", { name: "Ce que le sponsor reçoit" }), "Logo sur le site");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(changeSponsorPack).toHaveBeenCalledWith("I4", {
      minimum_value: null,
      currency: "DZD",
      benefits: "Logo sur le site",
      notes: "",
    });
  });

  it("adds a pack, offered to the sponsors, and removes it while no sponsor has it", async () => {
    const user = userEvent.setup();
    vi.mocked(createSponsorPack).mockRejectedValueOnce(new ApiError(400, "Ce nom de pack est déjà pris."));
    vi.mocked(fetchSponsorPacks).mockResolvedValue([pack("I4"), pack("V16", true)]);
    renderWithProviders(<SponsorsPage />);
    await user.click(await screen.findByRole("button", { name: "Ajouter un pack" }));
    expect(screen.getByRole("button", { name: "Ajouter le pack" })).toBeDisabled(); // its name is missing
    await user.type(screen.getByRole("textbox", { name: "Nom du pack" }), " W12 ");
    await user.click(screen.getByRole("button", { name: "Ajouter le pack" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ce nom de pack est déjà pris.");
    await user.click(screen.getByRole("button", { name: "Ajouter le pack" }));
    expect(createSponsorPack).toHaveBeenLastCalledWith({
      code: "W12",
      minimum_value: null,
      currency: "DZD",
      benefits: "",
      notes: "",
    });
    // The first five stay; an added one is removed after a confirmation.
    await user.click(await screen.findByRole("button", { name: "Modifier le pack I4" }));
    expect(screen.queryByRole("button", { name: "Supprimer" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Modifier le pack V16" }));
    await user.click(screen.getByRole("button", { name: "Supprimer" }));
    expect(deleteSponsorPack).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Supprimer définitivement" }));
    expect(vi.mocked(deleteSponsorPack).mock.calls[0][0]).toBe("V16");
    await user.click(screen.getByRole("button", { name: "Ajouter un sponsor" }));
    expect(screen.getAllByRole("option", { name: "V16" })).toHaveLength(1); // in the form
  });

  it("shows a member in charge their sponsor without the amounts, the packs nor the buttons", async () => {
    vi.mocked(fetchFinanceSummary).mockResolvedValue({
      ...RIGHTS,
      can_see_all: false,
      can_see_budgets: false,
      can_see_plan: false,
      can_manage_sponsors: false,
    });
    const hidden = { amount: null, estimated_value: null, total_value: null };
    const permissions = { edit: false, see_amounts: false };
    vi.mocked(fetchSponsors).mockResolvedValue(listOf([{ ...STEEL, ...hidden, permissions }]));
    renderWithProviders(<SponsorsPage />);
    expect(await screen.findByRole("row", { name: /Aciéries Exemple/ })).toHaveTextContent("Samir Contact");
    expect(screen.queryByRole("columnheader", { name: "Valeur totale" })).not.toBeInTheDocument();
    for (const name of ["Ajouter un sponsor", "Exporter en Excel"]) {
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
    }
    expect(screen.queryByText("Totaux par pack")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Budgets" })).not.toBeInTheDocument();
    expect(fetchSponsorPacks).not.toHaveBeenCalled();
  });

  it("tells the others who follows the sponsors", async () => {
    vi.mocked(fetchFinanceSummary).mockResolvedValue({
      ...RIGHTS,
      can_see_sponsors: false,
      can_manage_sponsors: false,
    });
    renderWithProviders(<SponsorsPage />);
    expect(await screen.findByText(/Les sponsors sont réservés aux Opérations/)).toBeInTheDocument();
    expect(fetchSponsors).not.toHaveBeenCalled();
  });
});

describe("SponsorView", () => {
  it("shows the sponsor and changes it", async () => {
    const user = userEvent.setup();
    vi.mocked(changeSponsor).mockResolvedValue(DETAIL);
    renderWithProviders(<SponsorView />);
    expect(await screen.findByRole("heading", { level: 1, name: "Aciéries Exemple" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "0550 00 00 00" })).toHaveAttribute("href", "tel:0550000000");
    expect(screen.getByRole("link", { name: "EV 2027" })).toHaveAttribute("href", "/fr/projects/4");
    await user.click(screen.getByRole("button", { name: "Modifier" }));
    // Without "Matériel", what is worth besides the money goes too.
    await user.click(screen.getByRole("checkbox", { name: "Matériel" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "Statut" }), "received");
    await user.selectOptions(screen.getByRole("combobox", { name: "Responsable" }), "Personne");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(changeSponsor).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        types: ["finances"],
        amount: "300000",
        estimated_value: null,
        status: "received",
        confirmed_at: "2026-10-05",
        managed_by_id: null,
        managed_by_name: "",
      }),
    );
  });

  it("removes a sponsor after a confirmation, not one with something linked", async () => {
    const user = userEvent.setup();
    const { unmount } = renderWithProviders(<SponsorView />);
    await user.click(await screen.findByRole("button", { name: "Supprimer" }));
    expect(deleteSponsor).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Supprimer définitivement" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/finance/sponsors"));
    unmount();
    vi.mocked(fetchSponsor).mockResolvedValue({
      ...DETAIL,
      equipment: [{ id: 5, label: "Presse", quantity: null, date: null, season: null, cost: null, page_id: 5 }],
    });
    renderWithProviders(<SponsorView />);
    expect(await screen.findByRole("link", { name: "Presse" })).toHaveAttribute("href", "/fr/workshop/5");
    expect(screen.queryByRole("button", { name: "Supprimer" })).not.toBeInTheDocument();
  });

  it("adds an agreement and links a gift", async () => {
    const user = userEvent.setup();
    vi.mocked(addAgreement).mockResolvedValue(DETAIL);
    vi.mocked(linkToSponsor).mockRejectedValueOnce(new ApiError(400, "Il est déjà lié à un autre sponsor."));
    vi.mocked(fetchCandidates).mockResolvedValue([
      { id: 5, label: "Presse", quantity: null, date: null, season: null, cost: null, page_id: 5 },
    ]);
    renderWithProviders(<SponsorView />);
    await user.click(await screen.findByRole("button", { name: "Ajouter un accord" }));
    await user.type(screen.getByRole("textbox", { name: "Titre du document" }), "Convention");
    await user.type(screen.getByRole("textbox", { name: "Lien Google Drive" }), "https://drive.google.com/x");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(addAgreement).toHaveBeenCalledWith(1, "Convention", "https://drive.google.com/x");
    await user.click(screen.getByRole("button", { name: "Lier un don" }));
    await user.selectOptions(await screen.findByRole("combobox", { name: "Équipement" }), "Presse");
    await user.click(screen.getByRole("button", { name: "Lier" }));
    expect(linkToSponsor).toHaveBeenCalledWith(1, "equipment", 5, true);
    expect(await screen.findByRole("alert")).toHaveTextContent("Il est déjà lié à un autre sponsor.");
  });

  it("hides the amounts, the agreements and the buttons from a member in charge", async () => {
    vi.mocked(fetchSponsor).mockResolvedValue({
      ...DETAIL,
      amount: null,
      estimated_value: null,
      total_value: null,
      permissions: { edit: false, see_amounts: false },
    });
    renderWithProviders(<SponsorView />);
    expect(await screen.findByText("Les montants sont réservés aux Opérations et aux admins.")).toBeInTheDocument();
    expect(screen.getByText("Samir Contact")).toBeInTheDocument();
    for (const title of ["Accords", "Lignes du plan budgétaire", "Dons reçus"]) {
      expect(screen.queryByRole("heading", { name: title })).not.toBeInTheDocument();
    }
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("ProjectSponsors", () => {
  it("lists the sponsors of a project for those who follow them", async () => {
    renderWithProviders(<ProjectSponsors projectId={4} />);
    expect(await screen.findByRole("link", { name: "Aciéries Exemple" })).toBeInTheDocument();
    expect(asked()).toEqual({ project: 4, page_size: 100 });
  });

  it("asks nothing for the other members", async () => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    const { container } = renderWithProviders(<ProjectSponsors projectId={4} />);
    await waitFor(() => expect(fetchMe).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
    expect(fetchFinanceSummary).not.toHaveBeenCalled();
  });
});
