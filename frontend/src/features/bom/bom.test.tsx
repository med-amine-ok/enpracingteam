import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchProjects } from "@/features/work/api";
import { API_URL } from "@/lib/api/client";
import { me, project } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import {
  approveBom,
  createBom,
  createBomAssembly,
  createBomCostItem,
  createBomLine,
  createBomRevision,
  createBomSection,
  createRateCatalogItem,
  deleteBomAssembly,
  deleteBomCostItem,
  deleteBomLine,
  deleteBomSection,
  deleteRateCatalogItem,
  downloadBomCsv,
  downloadBomPdf,
  fetchBom,
  fetchBomCompleteness,
  fetchBomProcurementPreview,
  fetchBomTemplates,
  fetchBoms,
  fetchRateCatalog,
  generateBomPurchaseRequests,
  requestBomChanges,
  resolveBomImageSrc,
  submitBom,
  type BomDocumentDetail,
  type BomDocumentList,
  type BomRateCatalogItem,
  type BomTemplate,
} from "./api";
import { BomListPage } from "./bom-list-page";
import { BomWorkspacePage } from "./bom-workspace-page";
import { RateCatalogPage } from "./rate-catalog-page";

const router = { push: vi.fn() };

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id: "42" }),
}));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => router,
}));
vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  fetchBomTemplates: vi.fn(),
  fetchRateCatalog: vi.fn(),
  createRateCatalogItem: vi.fn(),
  deleteRateCatalogItem: vi.fn(),
  fetchBoms: vi.fn(),
  fetchBom: vi.fn(),
  createBom: vi.fn(),
  fetchBomCompleteness: vi.fn(),
  createBomSection: vi.fn(),
  createBomAssembly: vi.fn(),
  createBomLine: vi.fn(),
  deleteBomSection: vi.fn(),
  deleteBomAssembly: vi.fn(),
  deleteBomLine: vi.fn(),
  createBomCostItem: vi.fn(),
  deleteBomCostItem: vi.fn(),
  submitBom: vi.fn(),
  approveBom: vi.fn(),
  requestBomChanges: vi.fn(),
  createBomRevision: vi.fn(),
  fetchBomProcurementPreview: vi.fn(),
  generateBomPurchaseRequests: vi.fn(),
  downloadBomPdf: vi.fn(),
  downloadBomCsv: vi.fn(),
}));

const FS_TEMPLATE: BomTemplate = {
  id: 1,
  code: "fs_cost_bom_v1",
  name: "Formula Student Cost & Carbon BOM",
  description: "9 FSUK systems",
  export_renderer: "fs_cost_pdf",
  default_currency: "EUR",
  enable_make_buy: true,
  enable_pmft_breakdown: true,
  enable_carbon_footprint: true,
  enable_cover_page: true,
  default_sections_json: [],
  is_system_seeded: true,
  is_active: true,
};

const RATE_ALU: BomRateCatalogItem = {
  id: 7,
  code: "mat-aluminium-raw",
  project: null,
  item_type: "M",
  item_type_display: "Material",
  name: "Aluminium 6061",
  default_unit: "kg",
  default_unit_cost: "12.000000",
  currency: "EUR",
  default_unit_carbon_kg: "8.240000",
  default_cost_comment: "EUR/kg",
  default_carbon_comment: "kg CO2e/kg",
  is_active: true,
  can_edit: true,
  can_delete: true,
  created_at: "2026-10-01T10:00:00Z",
  updated_at: "2026-10-01T10:00:00Z",
};

const BOM_SUMMARY: BomDocumentList = {
  id: 42,
  project: 1,
  project_code: "ic-2027",
  project_name: "Formula Student IC 2027",
  template: 1,
  template_code: "fs_cost_bom_v1",
  template_name: FS_TEMPLATE.name,
  code: "ic-2027-bom",
  title: "Formula Student IC 2027 — BOM",
  revision_number: 1,
  revision_label: "r1",
  previous_revision: null,
  status: "draft",
  currency: "EUR",
  metadata: { car_number: "19" },
  total_cost: "540.000000",
  total_carbon_kg: "16.480000",
  created_by: 1,
  created_by_name: "Lina Demo",
  submitted_at: null,
  approved_at: null,
  created_at: "2026-10-01T10:00:00Z",
  updated_at: "2026-10-02T10:00:00Z",
};

function makeDetail(overrides: Partial<BomDocumentDetail> = {}): BomDocumentDetail {
  return {
    ...BOM_SUMMARY,
    template_detail: FS_TEMPLATE,
    cover_image: "/api/bom/42/cover-image/",
    competition_logo: null,
    submitted_by: null,
    submitted_by_name: null,
    approved_by: null,
    approved_by_name: null,
    permissions: {
      can_manage: true,
      can_approve: true,
      can_edit_dept: true,
      can_contribute: true,
      can_submit: true,
      can_create_revision: false,
      can_manage_procurement: true,
    },
    sections: [
      {
        id: 100,
        bom: 42,
        code: "BR",
        name: "Brake System",
        color_hex: "#7FA6D6",
        sort_order: 1,
        total_cost: "540.000000",
        total_carbon_kg: "16.480000",
        created_at: "2026-10-01T10:00:00Z",
        updated_at: "2026-10-01T10:00:00Z",
        assemblies: [
          {
            id: 200,
            section: 100,
            code: "0007",
            name: "Calipers & Brackets",
            sort_order: 1,
            owner_org_unit: 2,
            owner_org_unit_name: "Chassis",
            subsystem: null,
            subsystem_name: null,
            total_cost: "540.000000",
            total_carbon_kg: "16.480000",
            can_edit: true,
            can_add_line: true,
            created_at: "2026-10-01T10:00:00Z",
            updated_at: "2026-10-01T10:00:00Z",
            lines: [
              {
                id: 300,
                assembly: 200,
                line_code: "BR-0007-001",
                sequence_number: 1,
                name: "Wilwood Caliper",
                make_or_buy: "b",
                make_or_buy_display: "Bought",
                comments: "",
                quantity: "4.0000",
                unit: "pcs",
                unit_cost: "120.000000",
                cost_comments: "",
                unit_carbon_kg: null,
                carbon_comments: "",
                extended_cost: "480.000000",
                extended_carbon_kg: "0.000000",
                catalog_part: 10,
                catalog_part_name: "Wilwood Caliper",
                stock_available_qty: 1,
                shortage_qty: "3",
                owner_org_unit: null,
                owner_org_unit_name: null,
                subsystem: null,
                subsystem_name: null,
                needs_review: false,
                review_note: "",
                cost_items: [],
                created_at: "2026-10-01T10:00:00Z",
                updated_at: "2026-10-01T10:00:00Z",
              },
              {
                id: 301,
                assembly: 200,
                line_code: "BR-0007-002",
                sequence_number: 2,
                name: "Caliper Bracket",
                make_or_buy: "m",
                make_or_buy_display: "Made",
                comments: "",
                quantity: "2.0000",
                unit: "pcs",
                unit_cost: "30.000000",
                cost_comments: "",
                unit_carbon_kg: "8.240000",
                carbon_comments: "",
                extended_cost: "60.000000",
                extended_carbon_kg: "16.480000",
                catalog_part: null,
                catalog_part_name: null,
                stock_available_qty: null,
                shortage_qty: null,
                owner_org_unit: null,
                owner_org_unit_name: null,
                subsystem: null,
                subsystem_name: null,
                needs_review: true,
                review_note: "Verify CNC rate",
                cost_items: [
                  {
                    id: 400,
                    bom_line: 301,
                    item_code: "BR-0007-002-0001",
                    sequence_number: 1,
                    item_type: "M",
                    item_type_display: "Material",
                    name: "Aluminium 6061",
                    comments: "",
                    quantity: "2.5000",
                    unit: "kg",
                    unit_cost: "12.000000",
                    cost_comments: "",
                    unit_carbon_kg: "8.240000",
                    carbon_comments: "",
                    extended_cost: "30.000000",
                    extended_carbon_kg: "20.600000",
                    rate_catalog_item: 7,
                    catalog_part: null,
                    stock_available_qty: null,
                    needs_review: false,
                    review_note: "",
                    created_at: "2026-10-01T10:00:00Z",
                    updated_at: "2026-10-01T10:00:00Z",
                  },
                ],
                created_at: "2026-10-01T10:00:00Z",
                updated_at: "2026-10-01T10:00:00Z",
              },
            ],
          },
        ],
      },
    ],
    approval_logs: [
      {
        id: 1,
        from_status: null,
        to_status: "draft",
        actor: 1,
        actor_name: "Lina Demo",
        comment: "Created from template fs_cost_bom_v1",
        created_at: "2026-10-01T10:00:00Z",
      },
    ],
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(fetchMe).mockResolvedValue(
    me({
      capabilities: {
        ...me().capabilities,
        is_club_admin: true,
      },
    }),
  );
  vi.mocked(fetchProjects).mockResolvedValue([project(1, "Formula Student IC 2027", { code: "ic-2027" })]);
  vi.mocked(fetchBomTemplates).mockResolvedValue([FS_TEMPLATE]);
  vi.mocked(fetchRateCatalog).mockResolvedValue([RATE_ALU]);
  vi.mocked(fetchBoms).mockResolvedValue([BOM_SUMMARY]);
  vi.mocked(fetchBom).mockResolvedValue(makeDetail());
});

describe("resolveBomImageSrc", () => {
  it("prefixes private authenticated API image paths with API_URL", () => {
    expect(resolveBomImageSrc("/api/bom/42/cover-image/")).toBe(`${API_URL}/api/bom/42/cover-image/`);
    expect(resolveBomImageSrc(null)).toBeNull();
  });
});

describe("BomListPage", () => {
  it("lists BOMs and lets a manager create a new BOM", async () => {
    const user = userEvent.setup();
    vi.mocked(createBom).mockResolvedValue(makeDetail({ id: 99 }));
    renderWithProviders(<BomListPage />);

    expect(await screen.findByRole("link", { name: "Formula Student IC 2027 — BOM" })).toHaveAttribute(
      "href",
      "/fr/bom/42",
    );
    await user.click(screen.getByRole("button", { name: "Nouvelle BOM" }));
    await user.selectOptions(screen.getAllByRole("combobox", { name: "Projet" })[0], "1");
    await user.type(screen.getByRole("textbox", { name: "Titre" }), "EV 2027 BOM");
    await user.click(screen.getByRole("button", { name: "Créer" }));

    await waitFor(() =>
      expect(createBom).toHaveBeenCalledWith(
        expect.objectContaining({
          project_id: 1,
          template_code: "fs_cost_bom_v1",
          title: "EV 2027 BOM",
          populate_default_sections: true,
        }),
      ),
    );
    expect(router.push).toHaveBeenCalledWith("/bom/99");
  });

  it("hides New BOM button for regular members", async () => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    renderWithProviders(<BomListPage />);
    await screen.findByRole("link", { name: "Formula Student IC 2027 — BOM" });
    expect(screen.queryByRole("button", { name: "Nouvelle BOM" })).not.toBeInTheDocument();
  });

  it("asks the API for one project or one status, and searches in the list it has", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchBoms).mockResolvedValue([
      BOM_SUMMARY,
      { ...BOM_SUMMARY, id: 43, title: "Remorque", code: "remorque", status: "approved" },
    ]);
    renderWithProviders(<BomListPage />);
    await screen.findByRole("link", { name: "Remorque" });

    await user.type(screen.getByRole("searchbox", { name: "Rechercher" }), "remor");
    await waitFor(() =>
      expect(screen.queryByRole("link", { name: "Formula Student IC 2027 — BOM" })).not.toBeInTheDocument(),
    );
    expect(screen.getByRole("link", { name: "Remorque" })).toBeInTheDocument();
    await user.type(screen.getByRole("searchbox", { name: "Rechercher" }), "zzz");
    expect(await screen.findByText("Aucun document BOM ne correspond aux filtres actifs.")).toBeInTheDocument();

    await user.selectOptions(screen.getByRole("combobox", { name: "Projet" }), "1");
    await user.selectOptions(screen.getByRole("combobox", { name: "Statut" }), "approved");
    await waitFor(() => expect(fetchBoms).toHaveBeenLastCalledWith({ project: 1, status: "approved" }));
  });

  it("creates a copy of an existing BOM, without the default sections", async () => {
    const user = userEvent.setup();
    vi.mocked(createBom).mockResolvedValue(makeDetail({ id: 99 }));
    renderWithProviders(<BomListPage />);
    await screen.findByRole("link", { name: "Formula Student IC 2027 — BOM" });
    await user.click(screen.getByRole("button", { name: "Nouvelle BOM" }));

    await user.click(screen.getByRole("button", { name: "Créer" }));
    expect(await screen.findByText("Le projet et le titre sont obligatoires.")).toBeInTheDocument();
    expect(createBom).not.toHaveBeenCalled();

    await user.selectOptions(screen.getAllByRole("combobox", { name: "Projet" })[0], "1");
    await user.type(screen.getByRole("textbox", { name: "Titre" }), "Copie");
    await user.click(screen.getByRole("checkbox", { name: "Pré-remplir les sections par défaut du modèle" }));
    await user.selectOptions(screen.getByRole("combobox", { name: /Cloner depuis/ }), "42");
    expect(screen.getByRole("checkbox", { name: /Pré-remplir les sections/ })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Créer" }));
    await waitFor(() =>
      expect(createBom).toHaveBeenCalledWith(
        expect.objectContaining({ title: "Copie", clone_from_bom_id: 42, populate_default_sections: false }),
      ),
    );
  });
});

describe("BomWorkspacePage", () => {
  it("renders the 4-level BOM tree, rate-catalog autocomplete, completeness audit, procurement bridge, workflow and exports", async () => {
    const user = userEvent.setup();
    vi.mocked(createBomLine).mockResolvedValue(makeDetail().sections[0].assemblies[0].lines[0]);
    vi.mocked(createBomCostItem).mockResolvedValue(makeDetail().sections[0].assemblies[0].lines[1].cost_items[0]);
    vi.mocked(fetchBomCompleteness).mockResolvedValue({
      bom_id: 42,
      revision_label: "r1",
      status: "draft",
      total_lines: 2,
      bought_lines: 1,
      made_lines: 1,
      priced_lines: 2,
      unpriced_bought_line_ids: [],
      empty_made_line_ids: [],
      unpriced_made_line_ids: [],
      unpriced_cost_item_ids: [],
      flagged_review_line_ids: [301],
      flagged_review_cost_item_ids: [],
      missing_metadata_fields: [],
      completion_pct: 100,
      is_ready_for_submission: true,
      total_cost: "540.000000",
      total_carbon_kg: "16.480000",
    });
    vi.mocked(fetchBomProcurementPreview).mockResolvedValue({
      bom_id: 42,
      revision_label: "r1",
      currency: "EUR",
      total_purchasable_items: 1,
      items_with_shortage: 1,
      items: [
        {
          source_type: "line",
          source_id: 300,
          code: "BR-0007-001",
          section_code: "BR",
          assembly_name: "Calipers & Brackets",
          parent_part_name: null,
          name: "Wilwood Caliper",
          classification: "b",
          required_qty: "4.0000",
          unit: "pcs",
          catalog_part_id: 10,
          estimated_unit_cost: "120.000000",
          stock_available_qty: 1,
          existing_open_pr_qty: 0,
          recommended_order_qty: 3,
        },
      ],
    });
    vi.mocked(generateBomPurchaseRequests).mockResolvedValue({
      created: [
        {
          id: 501,
          part_id: 10,
          quantity: 3,
          status: "a_valider_chef",
          bom_line_id: 300,
          bom_cost_item_id: null,
        },
      ],
    });
    vi.mocked(submitBom).mockResolvedValue(makeDetail({ status: "in_review" }));
    vi.mocked(downloadBomPdf).mockResolvedValue(undefined);
    vi.mocked(downloadBomCsv).mockResolvedValue(undefined);

    renderWithProviders(<BomWorkspacePage />);

    // Verify 4-level tree rendered
    expect(await screen.findByText("Brake System")).toBeInTheDocument();
    expect(screen.getByText("Calipers & Brackets")).toBeInTheDocument();
    expect(screen.getByText("Wilwood Caliper")).toBeInTheDocument();
    expect(screen.getByText("Caliper Bracket")).toBeInTheDocument();
    expect(screen.getByText("Aluminium 6061")).toBeInTheDocument();

    // Add P/M/F/T item with rate catalog preset autocomplete
    await user.click(screen.getByRole("button", { name: "Ajouter P/M/F/T" }));
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Pré-remplir depuis le catalogue (facultatif)" }),
      "7",
    );
    expect(screen.getByRole("textbox", { name: "Nom du poste" })).toHaveValue("Aluminium 6061");
    await user.click(screen.getByRole("button", { name: "Créer" }));
    await waitFor(() =>
      expect(createBomCostItem).toHaveBeenCalledWith(
        301,
        expect.objectContaining({
          item_type: "M",
          name: "Aluminium 6061",
          rate_catalog_item_id: 7,
        }),
      ),
    );

    // Open completeness drawer
    await user.click(screen.getByRole("button", { name: "Complétude" }));
    expect(await screen.findByText("Prête pour soumission")).toBeInTheDocument();

    // Open procurement bridge & generate purchase request
    await user.click(screen.getByRole("button", { name: "Pont achats" }));
    const panel = await screen.findByRole("region", { name: "Pont achats & ruptures de stock" });
    await user.click(within(panel).getByRole("button", { name: "Tout sélectionner (déficits)" }));
    await user.click(within(panel).getByRole("button", { name: "Générer 1 demande(s) d'achat" }));
    await waitFor(() =>
      expect(generateBomPurchaseRequests).toHaveBeenCalledWith(
        42,
        expect.objectContaining({
          selections: [{ source_type: "line", source_id: 300, quantity: 3 }],
        }),
      ),
    );
    expect(await screen.findByText(/1 demande\(s\) d'achat créée\(s\)/)).toBeInTheDocument();

    // Submit workflow & exports
    await user.click(screen.getByRole("button", { name: "Soumettre en revue" }));
    await waitFor(() => expect(submitBom).toHaveBeenCalledWith(42));

    await user.click(screen.getByRole("button", { name: "Exporter PDF" }));
    expect(downloadBomPdf).toHaveBeenCalledWith(42, "ic-2027-bom-r1.pdf");
    await user.click(screen.getByRole("button", { name: "Exporter CSV" }));
    expect(downloadBomCsv).toHaveBeenCalledWith(42, "ic-2027-bom-r1.csv");
  });

  it("shows read-only lock banner on approved BOM and lets managers branch r2", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchBom).mockResolvedValue(
      makeDetail({
        status: "approved",
        permissions: {
          can_manage: true,
          can_approve: true,
          can_edit_dept: true,
          can_contribute: true,
          can_submit: false,
          can_create_revision: true,
          can_manage_procurement: true,
        },
      }),
    );
    vi.mocked(createBomRevision).mockResolvedValue(makeDetail({ id: 43, revision_number: 2, revision_label: "r2" }));

    renderWithProviders(<BomWorkspacePage />);
    expect(await screen.findByText(/Instantané en lecture seule/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Ajouter une section" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Nouvelle révision" }));
    await waitFor(() => expect(createBomRevision).toHaveBeenCalledWith(42));
    expect(router.push).toHaveBeenCalledWith("/bom/43");
  });

  it("lets approvers approve or request changes with mandatory comment", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchBom).mockResolvedValue(
      makeDetail({
        status: "in_review",
        permissions: {
          can_manage: true,
          can_approve: true,
          can_edit_dept: true,
          can_contribute: true,
          can_submit: false,
          can_create_revision: false,
          can_manage_procurement: true,
        },
      }),
    );
    vi.mocked(approveBom).mockResolvedValue(makeDetail({ status: "approved" }));
    vi.mocked(requestBomChanges).mockResolvedValue(makeDetail({ status: "draft" }));

    renderWithProviders(<BomWorkspacePage />);
    await user.click(await screen.findByRole("button", { name: "Demander des modifications" }));
    expect(screen.getByRole("button", { name: "Renvoyer en brouillon" })).toBeDisabled();
    await user.type(screen.getByRole("textbox", { name: "Commentaire de revue (obligatoire)" }), "Fix brake prices");
    await user.click(screen.getByRole("button", { name: "Renvoyer en brouillon" }));
    await waitFor(() => expect(requestBomChanges).toHaveBeenCalledWith(42, "Fix brake prices"));
  });

  it("adds a section, an assembly and a bought part", async () => {
    const user = userEvent.setup();
    const detail = makeDetail();
    vi.mocked(createBomSection).mockResolvedValue(detail.sections[0]);
    vi.mocked(createBomAssembly).mockResolvedValue(detail.sections[0].assemblies[0]);
    vi.mocked(createBomLine).mockResolvedValue(detail.sections[0].assemblies[0].lines[0]);
    renderWithProviders(<BomWorkspacePage />);

    await user.click(await screen.findByRole("button", { name: "Ajouter une section" }));
    expect(screen.getByRole("button", { name: "Créer" })).toBeDisabled();
    await user.type(screen.getByRole("textbox", { name: "Code section" }), "en");
    await user.type(screen.getByRole("textbox", { name: "Nom de la section" }), "Moteur");
    await user.click(screen.getByRole("button", { name: "Créer" }));
    await waitFor(() =>
      expect(createBomSection).toHaveBeenCalledWith(42, { code: "EN", name: "Moteur", color_hex: "#7FA6D6" }),
    );
    await waitFor(() => expect(screen.queryByRole("textbox", { name: "Code section" })).not.toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Ajouter un ensemble" }));
    await user.type(screen.getByRole("textbox", { name: "Nom de l'ensemble" }), "Pédalier");
    await user.click(screen.getByRole("button", { name: "Créer" }));
    await waitFor(() => expect(createBomAssembly).toHaveBeenCalledWith(100, { name: "Pédalier" }));
    await waitFor(() => expect(screen.queryByRole("textbox", { name: "Nom de l'ensemble" })).not.toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Ajouter une pièce" }));
    await user.type(screen.getByRole("textbox", { name: "Nom de la pièce" }), "Disque");
    await user.clear(screen.getByRole("spinbutton", { name: "Quantité" }));
    await user.type(screen.getByRole("spinbutton", { name: "Quantité" }), "4");
    await user.type(screen.getByRole("spinbutton", { name: "Coût unitaire" }), "25.5");
    await user.click(screen.getByRole("button", { name: "Créer" }));
    await waitFor(() =>
      expect(createBomLine).toHaveBeenCalledWith(200, {
        name: "Disque",
        make_or_buy: "b",
        quantity: "4",
        unit: "pcs",
        unit_cost: "25.5",
      }),
    );
  });

  it("deletes each level of the tree by its own button", async () => {
    const user = userEvent.setup();
    vi.mocked(deleteBomCostItem).mockResolvedValue(undefined);
    vi.mocked(deleteBomLine).mockResolvedValue(undefined);
    vi.mocked(deleteBomAssembly).mockResolvedValue(undefined);
    vi.mocked(deleteBomSection).mockResolvedValue(undefined);
    renderWithProviders(<BomWorkspacePage />);

    await user.click(await screen.findByRole("button", { name: "Supprimer le poste Aluminium 6061" }));
    await waitFor(() => expect(deleteBomCostItem).toHaveBeenCalledWith(400));
    await user.click(screen.getByRole("button", { name: "Supprimer la pièce Wilwood Caliper" }));
    await waitFor(() => expect(deleteBomLine).toHaveBeenCalledWith(300));
    await user.click(screen.getByRole("button", { name: "Supprimer l'ensemble Calipers & Brackets" }));
    await waitFor(() => expect(deleteBomAssembly).toHaveBeenCalledWith(200));
    await user.click(screen.getByRole("button", { name: "Supprimer la section Brake System" }));
    await waitFor(() => expect(deleteBomSection).toHaveBeenCalledWith(100));
  });

  it("folds the tree, shows the stock and the history, and opens another revision", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchBoms).mockResolvedValue([
      BOM_SUMMARY,
      { ...BOM_SUMMARY, id: 41, revision_number: 0, revision_label: "r0", status: "superseded" },
    ]);
    renderWithProviders(<BomWorkspacePage />);

    const details = await screen.findByRole("button", { name: "Afficher le détail P/M/F/T pour Caliper Bracket" });
    expect(details).toHaveAttribute("aria-expanded", "true");
    await user.click(details);
    expect(screen.queryByText("Aluminium 6061")).not.toBeInTheDocument();

    const section = screen.getByRole("button", { name: /Brake System/, expanded: true });
    await user.click(section);
    expect(screen.queryByText("Wilwood Caliper")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Stock en direct" }));
    await waitFor(() => expect(fetchBom).toHaveBeenLastCalledWith(42, true));

    await user.click(await screen.findByRole("button", { name: "Historique (1)" }));
    expect(screen.getByText("Created from template fs_cost_bom_v1")).toBeInTheDocument();

    await user.selectOptions(await screen.findByRole("combobox", { name: "Changer de révision BOM" }), "41");
    expect(router.push).toHaveBeenCalledWith("/bom/41");
  });

  it("shows a member without rights the whole tree, and no button that changes it", async () => {
    const detail = makeDetail({
      permissions: {
        can_manage: false,
        can_approve: false,
        can_edit_dept: false,
        can_contribute: false,
        can_submit: false,
        can_create_revision: false,
        can_manage_procurement: false,
      },
    });
    const [section] = detail.sections;
    const assemblies = section.assemblies.map((item) => ({ ...item, can_edit: false, can_add_line: false }));
    vi.mocked(fetchBom).mockResolvedValue({ ...detail, sections: [{ ...section, assemblies }] });
    renderWithProviders(<BomWorkspacePage />);

    expect(await screen.findByText("Wilwood Caliper")).toBeInTheDocument();
    expect(screen.getByText("Aluminium 6061")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Ajouter|Supprimer|Soumettre|Approuver|Pont achats/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Exporter PDF" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Complétude" })).toBeInTheDocument();
  });
});

describe("RateCatalogPage", () => {
  it("lists rates and lets admins create and delete P/M/F/T rates", async () => {
    const user = userEvent.setup();
    vi.mocked(createRateCatalogItem).mockResolvedValue({ ...RATE_ALU, id: 8, name: "TIG Welding" });
    vi.mocked(deleteRateCatalogItem).mockResolvedValue(undefined);
    renderWithProviders(<RateCatalogPage />);

    expect(await screen.findByText("Aluminium 6061")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Nouveau taux" }));
    await user.selectOptions(screen.getAllByRole("combobox", { name: "Type de poste" })[0], "P");
    await user.type(screen.getByRole("textbox", { name: "Nom" }), "TIG Welding");
    await user.type(screen.getByRole("spinbutton", { name: "Coût unitaire" }), "15.58");
    await user.click(screen.getByRole("button", { name: "Créer" }));
    await waitFor(() =>
      expect(createRateCatalogItem).toHaveBeenCalledWith(
        expect.objectContaining({ item_type: "P", name: "TIG Welding", default_unit_cost: "15.58" }),
      ),
    );

    await user.click(screen.getByRole("button", { name: "Supprimer le taux Aluminium 6061" }));
    await waitFor(() => expect(deleteRateCatalogItem).toHaveBeenCalledWith(7));
  });
});
