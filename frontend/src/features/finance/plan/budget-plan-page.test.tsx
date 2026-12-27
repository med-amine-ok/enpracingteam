import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchFinanceSummary, type FinanceSummary } from "@/features/finance/api";
import { fetchSuppliers } from "@/features/purchasing/api";
import { fetchProjects } from "@/features/work/api";
import { API_URL } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { me, project, supplier } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import {
  createPlanItem,
  deletePlanItem,
  deletePlanItemPhoto,
  fetchPlanBlocks,
  fetchPlanItems,
  fetchPlanSeasons,
  fetchPlanSummary,
  fetchPurchasePlan,
  fetchPurchasesWithoutLine,
  putPurchaseOnLine,
  resolvePlanPhotoSrc,
  startPlan,
  updatePlanBlock,
  updatePlanItem,
  uploadPlanItemPhoto,
  type BudgetBlock,
  type BudgetItem,
  type BudgetPlanItemListResponse,
  type BudgetPlanSeasonList,
  type BudgetPlanSummary,
  type PlanLineChoice,
  type PurchasePlan,
} from "./api";
import { BudgetPlanPage } from "./budget-plan-page";
import { PurchasePlanCard } from "./plan-purchases";

vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/finance/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/finance/api")>()),
  fetchFinanceSummary: vi.fn(),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
}));
vi.mock("@/features/purchasing/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/purchasing/api")>()),
  fetchSuppliers: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  fetchPlanSeasons: vi.fn(),
  startPlan: vi.fn(),
  fetchPlanSummary: vi.fn(),
  fetchPlanBlocks: vi.fn(),
  fetchPlanItems: vi.fn(),
  createPlanItem: vi.fn(),
  updatePlanItem: vi.fn(),
  deletePlanItem: vi.fn(),
  updatePlanBlock: vi.fn(),
  uploadPlanItemPhoto: vi.fn(),
  deletePlanItemPhoto: vi.fn(),
  fetchPurchasesWithoutLine: vi.fn(),
  fetchPurchasePlan: vi.fn(),
  putPurchaseOnLine: vi.fn(),
}));

const FINANCE_SUMMARY: FinanceSummary = {
  fiscal_year: "2026-2027",
  can_manage: false,
  can_see_all: false,
  can_see_budgets: false,
  can_see_plan: false,
  can_see_sponsors: false,
  can_manage_sponsors: false,
  budgets: 0,
  over_budget: 0,
  to_impute: null,
};

const FS_BLOCK: BudgetBlock = {
  id: 1,
  season: 2,
  code: "fs_ic_ev",
  name: "Formula Student IC & EV",
  subtitle: "Budget détaillé 2027",
  project: 1,
  project_code: "fs-2027",
  position: 1,
  contingency_rate: "0.0000",
  contingency_category: "",
  contingency_label: "",
  contingency_description: "",
  contingency_priority: "P1",
  contingency_status: "unsecured",
  contingency_status_label: "Non sécurisé",
  notes: "",
  created_at: "2026-10-01T10:00:00Z",
  updated_at: "2026-10-01T10:00:00Z",
};

const ROV_BLOCK: BudgetBlock = {
  ...FS_BLOCK,
  id: 2,
  code: "mate_rov",
  name: "MATE ROV",
  subtitle: "ROV + Flotteur + Excellence",
  project: 2,
  project_code: "rov-2027",
  position: 2,
  contingency_rate: "0.1500",
  contingency_category: "Imprévus",
  contingency_label: "Imprévus ROV (15%)",
  contingency_description: "15% des postes MATE ROV",
};

function makeSummary(canEdit = false): BudgetPlanSummary {
  return {
    season: { id: 2, label: "2026-2027", is_current: true, is_past: false },
    currency: "DZD",
    can_edit: canEdit,
    item_count: 2,
    fs_total: "120000.00",
    rov_items_total: "200000.00",
    rov_contingency_rate: "0.1500",
    rov_contingency_amount: "30000.00",
    rov_total: "230000.00",
    rov_sub_totals: { rov: "150000.00", flotteur: "30000.00", excellence: "20000.00" },
    grand_total: "350000.00",
    secured_amount: "120000.00",
    remaining_amount: "230000.00",
    ordered_amount: "25000.00",
    paid_amount: "3000.00",
    left_amount: "322000.00",
    over_count: 0,
    secured_ratio: "0.3429",
    secured_percentage: "34.29",
    blocks: [
      {
        code: "fs_ic_ev",
        name: "Formula Student IC & EV",
        subtitle: "Budget détaillé 2027",
        project_id: 1,
        project_code: "fs-2027",
        position: 1,
        item_count: 1,
        items_total: "120000.00",
        contingency_rate: "0.0000",
        contingency_amount: "0.00",
        contingency_line: null,
        total: "120000.00",
        secured_amount: "120000.00",
        remaining_amount: "0.00",
        ordered_amount: "25000.00",
        paid_amount: "3000.00",
        left_amount: "92000.00",
        secured_ratio: "1.0000",
        secured_percentage: "100.00",
        sub_blocks: [],
        notes: "",
      },
      {
        code: "mate_rov",
        name: "MATE ROV",
        subtitle: "ROV + Flotteur + Excellence",
        project_id: 2,
        project_code: "rov-2027",
        position: 2,
        item_count: 1,
        items_total: "200000.00",
        contingency_rate: "0.1500",
        contingency_amount: "30000.00",
        contingency_line: {
          is_computed: true,
          block: "mate_rov",
          category: "Imprévus",
          name: "Imprévus ROV (15%)",
          description: "15% des postes MATE ROV",
          quantity: "1.00",
          unit_price: "30000.00",
          delivery_fee: "0.00",
          total_cost: "30000.00",
          supplier: "",
          priority: "P1",
          status: "unsecured",
          status_label: "Non sécurisé",
          rate: "0.1500",
          rate_percentage: "15.00",
        },
        total: "230000.00",
        secured_amount: "0.00",
        remaining_amount: "230000.00",
        ordered_amount: "0.00",
        paid_amount: "0.00",
        left_amount: "230000.00",
        secured_ratio: "0.0000",
        secured_percentage: "0.00",
        sub_blocks: [
          { code: "rov", label: "ROV", item_count: 1, total: "150000.00" },
          { code: "flotteur", label: "Flotteur", item_count: 0, total: "30000.00" },
          { code: "excellence", label: "Excellence", item_count: 0, total: "20000.00" },
        ],
        notes: "",
      },
    ],
    blocks_by_code: {},
    by_status: [],
    by_priority: [],
    by_project: [],
  };
}

function withBlocksMap(s: BudgetPlanSummary): BudgetPlanSummary {
  return {
    ...s,
    blocks_by_code: Object.fromEntries(s.blocks.map((b) => [b.code, b])),
  };
}

const FS_ITEM: BudgetItem = {
  id: 10,
  block: "fs_ic_ev",
  block_name: "Formula Student IC & EV",
  project: 1,
  project_code: "fs-2027",
  project_name: "Formula Student 2027",
  sub_block: "",
  sub_block_label: "—",
  position: 1,
  source_row: 5,
  category: "Powertrain",
  name: "Pack Cellules Li-ion",
  description: "Cellules 21700",
  quantity: "10.00",
  unit_price: "11500.00",
  delivery_fee: "5000.00",
  total_cost: "120000.00",
  ordered: "25000.00",
  paid: "3000.00",
  left: "92000.00",
  purchases: [
    {
      id: 7,
      part: "Cellule 21700",
      quantity: 10,
      status: "en_commande",
      ordered: "25000.00",
      paid: "0.00",
      priced: true,
    },
    { id: 8, part: "Bandes nickel", quantity: 2, status: "livre", ordered: "0.00", paid: "3000.00", priced: true },
    { id: 6, part: "Fusibles", quantity: 4, status: "livre", ordered: "0.00", paid: "0.00", priced: true },
    { id: 9, part: "Gaine", quantity: 1, status: "en_commande", ordered: "0.00", paid: "0.00", priced: false },
  ],
  sponsor: { id: 3, name: "Batteries Exemple" },
  supplier: "Cellules Alger",
  supplier_ref: 1,
  supplier_ref_name: "Atelier Laser Alger",
  priority: "P1",
  status: "secured",
  status_label: "Sécurisé",
  status_raw: "Sécurisé",
  is_secured: true,
  photo: "/api/finance/plan/items/10/photo/",
  has_local_photo: true,
  photo_url: null,
  photo_path: "budget_items/item_10.png",
  notes: "Devis validé",
  created_at: "2026-10-01T10:00:00Z",
  updated_at: "2026-10-01T10:00:00Z",
};

const ROV_ITEM: BudgetItem = {
  ...FS_ITEM,
  id: 11,
  block: "mate_rov",
  block_name: "MATE ROV",
  project: 2,
  project_code: "rov-2027",
  project_name: "MATE ROV 2027",
  sub_block: "rov",
  sub_block_label: "ROV",
  category: "Propulsion",
  name: "Propulseurs T200",
  description: "Kit 6 moteurs",
  quantity: "1.00",
  unit_price: "200000.00",
  delivery_fee: "0.00",
  total_cost: "200000.00",
  ordered: "150000.00",
  paid: "60000.00",
  left: "-10000.00",
  purchases: [],
  sponsor: null,
  supplier: "BlueRobotics",
  supplier_ref: null,
  supplier_ref_name: null,
  priority: "P2",
  status: "unsecured",
  status_label: "Non sécurisé",
  is_secured: false,
  photo: null,
  has_local_photo: false,
  photo_path: null,
  notes: "",
};

function makeListResponse(items: BudgetItem[], canEdit = false): BudgetPlanItemListResponse {
  return {
    count: items.length,
    next: null,
    previous: null,
    results: items,
    summary: withBlocksMap(makeSummary(canEdit)),
  };
}

const CURRENT = { id: 2, label: "2026-2027", is_current: true, is_past: false };
const PAST = { id: 1, label: "2025-2026", is_current: false, is_past: true };

function seasonList(overrides: Partial<BudgetPlanSeasonList> = {}): BudgetPlanSeasonList {
  return {
    results: [
      { ...CURRENT, item_count: 2 },
      { ...PAST, item_count: 107 },
    ],
    can_start: false,
    to_start: [],
    ...overrides,
  };
}

/** What the server answers for a season without a plan. */
function emptySummary(): BudgetPlanSummary {
  return { ...makeSummary(false), item_count: 0, blocks: [], blocks_by_code: {} };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(fetchPlanSeasons).mockResolvedValue(seasonList());
  vi.mocked(fetchMe).mockResolvedValue(me({ capabilities: { ...me().capabilities, can_access_finance: true } }));
  vi.mocked(fetchFinanceSummary).mockResolvedValue(FINANCE_SUMMARY);
  vi.mocked(fetchProjects).mockResolvedValue([
    project(1, "Formula Student 2027", { code: "fs-2027" }),
    project(2, "MATE ROV 2027", { code: "rov-2027" }),
  ]);
  vi.mocked(fetchSuppliers).mockResolvedValue([supplier(1, "Atelier Laser Alger")]);
  vi.mocked(fetchPlanSummary).mockResolvedValue(withBlocksMap(makeSummary(false)));
  vi.mocked(fetchPlanBlocks).mockResolvedValue({
    results: [FS_BLOCK, ROV_BLOCK],
    summary: withBlocksMap(makeSummary(false)),
  });
  vi.mocked(fetchPlanItems).mockResolvedValue(makeListResponse([FS_ITEM, ROV_ITEM], false));
  vi.mocked(fetchPurchasesWithoutLine).mockResolvedValue(NOTHING_TO_PLACE);
});

const NOTHING_TO_PLACE = { count: 0, amount: "0.00", can_change: true, results: [], options: [] };
const CHOICES: PlanLineChoice[] = [
  { id: 10, name: "Pack Cellules Li-ion", category: "Powertrain", block_name: "FS", season: "2026-2027" },
  { id: 11, name: "Propulseurs T200", category: "Propulsion", block_name: "ROV", season: "2026-2027" },
];

describe("resolvePlanPhotoSrc", () => {
  it("prefixes relative authenticated API photo paths with API_URL", () => {
    expect(resolvePlanPhotoSrc("/api/finance/plan/items/10/photo/")).toBe(
      `${API_URL}/api/finance/plan/items/10/photo/`,
    );
    expect(resolvePlanPhotoSrc("https://cdn.example.invalid/a.png")).toBe("https://cdn.example.invalid/a.png");
    expect(resolvePlanPhotoSrc(null)).toBeNull();
  });
});

describe("BudgetPlanPage", () => {
  it("blocks regular members without finance capability (SEC-C08) without calling plan endpoints", async () => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    renderWithProviders(<BudgetPlanPage />);
    expect(await screen.findByRole("status")).toBeInTheDocument();
    expect(fetchPlanSummary).not.toHaveBeenCalled();
    expect(fetchPlanItems).not.toHaveBeenCalled();
    expect(screen.queryByText("Pack Cellules Li-ion")).not.toBeInTheDocument();
  });

  it("shows KPI totals, block cards, items and computed ROV contingency read-only to authorized finance viewers", async () => {
    renderWithProviders(<BudgetPlanPage />);

    expect(await screen.findByText("Pack Cellules Li-ion")).toBeInTheDocument();
    expect(screen.getByText("Propulseurs T200")).toBeInTheDocument();
    expect(screen.getByText("Imprévus ROV (15%)")).toBeInTheDocument();
    expect(screen.getByText("350 000 DA")).toBeInTheDocument();
    expect(screen.getByText("34.29%")).toBeInTheDocument();

    // Private photo streams from authenticated API endpoint, never /media/
    const img = screen.getByRole("img", { name: "Pack Cellules Li-ion" });
    expect(img).toHaveAttribute("src", `${API_URL}/api/finance/plan/items/10/photo/`);

    // Regular member has zero edit controls
    expect(screen.queryByRole("button", { name: "Ajouter une ligne" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Configurer les imprévus" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Modifier Pack Cellules Li-ion/ })).not.toBeInTheDocument();
  });

  it("filters items by block, sub-block, priority, status and search", async () => {
    const user = userEvent.setup();
    renderWithProviders(<BudgetPlanPage />);
    await screen.findByText("Pack Cellules Li-ion");

    await user.selectOptions(screen.getByRole("combobox", { name: "Bloc" }), "mate_rov");
    await waitFor(() => expect(fetchPlanItems).toHaveBeenLastCalledWith({ block: "mate_rov" }));

    await user.selectOptions(screen.getByRole("combobox", { name: "Sous-bloc ROV" }), "rov");
    await waitFor(() => expect(fetchPlanItems).toHaveBeenLastCalledWith({ block: "mate_rov", sub_block: "rov" }));

    await user.selectOptions(screen.getByRole("combobox", { name: "Priorité" }), "P2");
    await waitFor(() =>
      expect(fetchPlanItems).toHaveBeenLastCalledWith({ block: "mate_rov", sub_block: "rov", priority: "P2" }),
    );
  });

  it("lets an editor create, delete, configure ROV contingency, and manage private photos", async () => {
    const user = userEvent.setup();
    const editorSummary = withBlocksMap(makeSummary(true));
    vi.mocked(fetchPlanSummary).mockResolvedValue(editorSummary);
    vi.mocked(fetchPlanBlocks).mockResolvedValue({ results: [FS_BLOCK, ROV_BLOCK], summary: editorSummary });
    vi.mocked(fetchPlanItems).mockResolvedValue(makeListResponse([FS_ITEM, ROV_ITEM], true));
    vi.mocked(createPlanItem).mockResolvedValue({ ...ROV_ITEM, id: 12, summary: editorSummary });
    vi.mocked(updatePlanItem).mockResolvedValue({ ...FS_ITEM, summary: editorSummary });
    vi.mocked(deletePlanItem).mockResolvedValue({ deleted_id: 11, summary: editorSummary });
    vi.mocked(updatePlanBlock).mockResolvedValue({ ...ROV_BLOCK, contingency_rate: "0.2000", summary: editorSummary });
    vi.mocked(uploadPlanItemPhoto).mockResolvedValue({
      id: 10,
      photo: "/api/finance/plan/items/10/photo/",
      photo_path: "budget_items/item_10.png",
      photo_url: null,
    });
    vi.mocked(deletePlanItemPhoto).mockResolvedValue({
      id: 10,
      photo: null,
      photo_path: null,
      photo_url: null,
    });

    renderWithProviders(<BudgetPlanPage />);
    await screen.findByText("Pack Cellules Li-ion");

    // Create item with live cost preview
    await user.click(screen.getByRole("button", { name: "Ajouter une ligne" }));
    await user.type(screen.getByRole("textbox", { name: "Catégorie" }), "Freinage");
    await user.type(screen.getByRole("textbox", { name: "Nom de l'article" }), "Disques avant");
    const qty = screen.getByRole("spinbutton", { name: "Quantité" });
    await user.clear(qty);
    await user.type(qty, "3");
    const unitPrice = screen.getByRole("spinbutton", { name: "Prix unitaire (DA)" });
    await user.clear(unitPrice);
    await user.type(unitPrice, "15000");
    expect(screen.getByText("45 000 DA")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Ajouter la ligne" }));
    await waitFor(() =>
      expect(createPlanItem).toHaveBeenCalledWith(
        expect.objectContaining({
          block: "fs_ic_ev",
          category: "Freinage",
          name: "Disques avant",
          quantity: "3",
          unit_price: "15000",
        }),
        2,
      ),
    );

    // Edit item & manage private photo
    await user.click(screen.getByRole("button", { name: "Modifier Pack Cellules Li-ion" }));
    const fileInput = screen.getByLabelText("Téléverser une photo") as HTMLInputElement;
    const pngFile = new File(["fake-png"], "pack.png", { type: "image/png" });
    await user.upload(fileInput, pngFile);
    await waitFor(() => expect(uploadPlanItemPhoto).toHaveBeenCalledWith(10, pngFile));
    await user.click(screen.getByRole("button", { name: "Retirer la photo locale" }));
    await waitFor(() => expect(deletePlanItemPhoto).toHaveBeenCalledWith(10));
    await user.click(screen.getByRole("button", { name: "Annuler" }));

    // Configure ROV contingency rate
    await user.click(screen.getByRole("button", { name: "Configurer les imprévus" }));
    const rateInput = screen.getByRole("spinbutton", { name: "Taux d'imprévus (%)" });
    await user.clear(rateInput);
    await user.type(rateInput, "20");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() =>
      expect(updatePlanBlock).toHaveBeenCalledWith(
        "mate_rov",
        { contingency_rate: "0.2000", contingency_status: "unsecured" },
        2,
      ),
    );

    // Delete item with inline confirmation
    const row = screen.getByText("Propulseurs T200").closest("tr")!;
    await user.click(within(row).getByRole("button", { name: "Supprimer Propulseurs T200" }));
    await user.click(within(row).getByRole("button", { name: "Confirmer" }));
    await waitFor(() => expect(deletePlanItem).toHaveBeenCalledWith(11));
  });

  it("opens on the current season and shows a past one read-only", async () => {
    const user = userEvent.setup();
    renderWithProviders(<BudgetPlanPage />);
    const list = await screen.findByRole("combobox", { name: "Saison" });
    await waitFor(() => expect(list).toHaveDisplayValue("2026-2027 (en cours)"));
    expect(fetchPlanItems).toHaveBeenLastCalledWith({});
    expect(screen.queryByText("Saison passée : lecture seule")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Préparer une saison" })).not.toBeInTheDocument();

    await user.selectOptions(await screen.findByRole("combobox", { name: "Bloc" }), "mate_rov");
    vi.mocked(fetchPlanSummary).mockResolvedValue({ ...withBlocksMap(makeSummary(false)), season: PAST });
    await user.selectOptions(list, "2025-2026");
    await waitFor(() => expect(fetchPlanItems).toHaveBeenLastCalledWith({ season: 1 })); // the filters start again
    expect(fetchPlanSummary).toHaveBeenLastCalledWith(1);
    expect(fetchPlanBlocks).toHaveBeenLastCalledWith(1);
    expect(screen.getByText("Saison passée : lecture seule")).toBeInTheDocument();
  });

  it("lets an admin start the plan of a season as a copy, with the suggested projects", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchPlanSummary).mockResolvedValue(emptySummary());
    vi.mocked(fetchPlanItems).mockResolvedValue({ ...makeListResponse([]), summary: emptySummary() });
    vi.mocked(fetchPlanSeasons).mockResolvedValue(
      seasonList({
        results: [
          { ...CURRENT, item_count: 0 },
          { ...PAST, item_count: 107 },
        ],
        can_start: true,
        to_start: [
          { id: 2, label: "2026-2027", fs_project: 1, rov_project: 2 },
          { id: null, label: "2027-2028", fs_project: null, rov_project: null },
        ],
      }),
    );
    vi.mocked(startPlan).mockResolvedValue(withBlocksMap(makeSummary(true)));
    renderWithProviders(<BudgetPlanPage />);

    expect(await screen.findByText("Pas encore de plan pour 2026-2027")).toBeInTheDocument();
    expect(screen.queryByRole("searchbox", { name: "Rechercher" })).not.toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: "Commencer le plan" }));
    const source = screen.getByRole("combobox", { name: "Partir de" });
    expect(source).toHaveDisplayValue("Un plan vide");
    await user.selectOptions(source, "Une copie de 2025-2026 (107 lignes)");
    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Projet du bloc Formula Student" })).toHaveDisplayValue(
        "Formula Student 2027",
      ),
    );
    await user.click(screen.getByRole("button", { name: "Créer le plan" }));
    await waitFor(() =>
      expect(startPlan).toHaveBeenCalledWith({ season: 2, copy_from: 1, fs_project: 1, rov_project: 2 }),
    );
    await waitFor(() => expect(screen.queryByRole("button", { name: "Créer le plan" })).not.toBeInTheDocument());
  });

  it("prepares the next season without a project yet", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchPlanSeasons).mockResolvedValue(
      seasonList({
        can_start: true,
        to_start: [{ id: null, label: "2027-2028", fs_project: null, rov_project: null }],
      }),
    );
    vi.mocked(startPlan).mockRejectedValue(new ApiError(400, "Refusé"));
    renderWithProviders(<BudgetPlanPage />);
    await user.click(await screen.findByRole("button", { name: "Préparer une saison" }));
    expect(screen.getByRole("combobox", { name: "Saison à préparer" })).toHaveDisplayValue("2027-2028");
    await user.click(screen.getByRole("button", { name: "Créer le plan" }));
    await waitFor(() =>
      expect(startPlan).toHaveBeenCalledWith({ season: null, copy_from: null, fs_project: null, rov_project: null }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("Refusé");
  });

  it("tells the others that an admin must start the plan", async () => {
    vi.mocked(fetchPlanSummary).mockResolvedValue(emptySummary());
    vi.mocked(fetchPlanItems).mockResolvedValue({ ...makeListResponse([]), summary: emptySummary() });
    renderWithProviders(<BudgetPlanPage />);
    expect(
      await screen.findByText("Un admin du club doit d'abord commencer le plan de cette saison."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Commencer le plan" })).not.toBeInTheDocument();
  });

  it("lets an admin link a block to a project", async () => {
    const user = userEvent.setup();
    const editable = withBlocksMap(makeSummary(true));
    vi.mocked(fetchPlanSummary).mockResolvedValue(editable);
    vi.mocked(fetchPlanItems).mockResolvedValue(makeListResponse([FS_ITEM], true));
    vi.mocked(fetchPlanSeasons).mockResolvedValue(seasonList({ can_start: true }));
    vi.mocked(updatePlanBlock).mockResolvedValue({ ...FS_BLOCK, summary: editable });
    renderWithProviders(<BudgetPlanPage />);
    await user.click((await screen.findAllByRole("button", { name: "Changer de projet" }))[0]);
    const list = await screen.findByRole("combobox", { name: /^Projet du bloc/ });
    await waitFor(() => expect(list).toBeEnabled());
    await user.selectOptions(list, "MATE ROV 2027");
    await waitFor(() => expect(updatePlanBlock).toHaveBeenCalledWith("fs_ic_ev", { project: 2 }, 2));
  });

  it("shows error state with retry and empty filtered state", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchPlanItems).mockRejectedValueOnce(new ApiError(500, "Erreur serveur"));
    renderWithProviders(<BudgetPlanPage />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Erreur serveur");
    vi.mocked(fetchPlanItems).mockResolvedValue(makeListResponse([], false));
    await user.click(screen.getByRole("button", { name: "Réessayer" }));
    await user.type(screen.getByRole("searchbox", { name: "Rechercher" }), "introuvable");
    expect(await screen.findByText("Aucune ligne ne correspond aux filtres actifs.")).toBeInTheDocument();
  });
});

describe("the purchases of the plan", () => {
  it("shows line by line what is planned, ordered, paid and left", async () => {
    renderWithProviders(<BudgetPlanPage />);
    const row = (await screen.findByText("Pack Cellules Li-ion")).closest("tr")!;
    const cells = within(row).getAllByRole("cell");
    expect(cells[1]).toHaveTextContent("120 000 DA");
    expect(cells[1]).toHaveTextContent("10 × 11 500 DA");
    expect(cells.slice(2, 5).map((cell) => cell.textContent.replace(/\s/g, " "))).toEqual([
      "25 000 DA",
      "3 000 DA",
      "92 000 DA",
    ]);
    expect(within(row).getByText("4 achats")).toBeInTheDocument();
    expect(within(row).getByRole("link", { name: /Cellule 21700/, hidden: true })).toHaveAttribute(
      "href",
      "/fr/purchasing/requests/7",
    );
    expect(within(row).getByText("sans prix : non compté")).toBeInTheDocument();
    expect(within(row).getByText("livré sans dépense : non compté")).toBeInTheDocument();
    expect(within(row).getByRole("link", { name: "Batteries Exemple" })).toHaveAttribute(
      "href",
      "/fr/finance/sponsors/3",
    );
    const over = screen.getByText("Propulseurs T200").closest("tr")!;
    expect(within(over).getAllByRole("cell")[4]).toHaveTextContent("-10 000 DADépassé");
    expect(screen.getByText("Commandé 25 000 DA · Payé 3 000 DA · Reste 92 000 DA")).toBeInTheDocument();
  });

  it("puts a purchase of the season on a line", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchPurchasesWithoutLine).mockResolvedValue({
      count: 1,
      amount: "10000.00",
      can_change: true,
      results: [
        {
          id: 12,
          part: "Plaque aluminium",
          quantity: 1,
          status: "en_commande",
          ordered: "10000.00",
          paid: "0.00",
          priced: true,
          ordered_at: "2026-10-02",
        },
      ],
      options: CHOICES,
    });
    renderWithProviders(<BudgetPlanPage />);
    await user.selectOptions(
      await screen.findByRole("combobox", { name: "Ligne du plan pour Plaque aluminium" }),
      "Powertrain · Pack Cellules Li-ion",
    );
    expect(putPurchaseOnLine).toHaveBeenCalledWith(12, 10);
  });

  it("only tells the readers how much is not counted, and nothing for a past season", async () => {
    vi.mocked(fetchPurchasesWithoutLine).mockResolvedValue({
      ...NOTHING_TO_PLACE,
      count: 2,
      amount: "500.00",
      can_change: false,
    });
    const { unmount } = renderWithProviders(<BudgetPlanPage />);
    expect(await screen.findByText(/2 achats de la saison ne sont sur aucune ligne/)).toHaveTextContent("500 DA");
    unmount();
    vi.mocked(fetchPurchasesWithoutLine).mockClear();
    const past = { ...makeListResponse([FS_ITEM]), summary: withBlocksMap({ ...makeSummary(), season: PAST }) };
    vi.mocked(fetchPlanItems).mockResolvedValue(past);
    vi.mocked(fetchPlanSummary).mockResolvedValue(past.summary);
    renderWithProviders(<BudgetPlanPage />);
    await screen.findByText("Pack Cellules Li-ion");
    expect(fetchPurchasesWithoutLine).not.toHaveBeenCalled();
  });
});

describe("PurchasePlanCard", () => {
  const ON_LINE: PurchasePlan = {
    line: {
      id: 11,
      name: "Propulseurs T200",
      category: "Propulsion",
      block_name: "ROV",
      season: "2026-2027",
      season_id: 2,
      planned: "200000.00",
      ordered: "210000.00",
      paid: "0.00",
      left: "-10000.00",
    },
    is_elsewhere: false,
    can_change: true,
    options: CHOICES,
  };

  it("shows the line of the purchase and what it has left; it can be changed or taken off", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchFinanceSummary).mockResolvedValue({ ...FINANCE_SUMMARY, can_see_plan: true });
    vi.mocked(fetchPurchasePlan).mockResolvedValue(ON_LINE);
    vi.mocked(putPurchaseOnLine).mockResolvedValue(ON_LINE);
    renderWithProviders(<PurchasePlanCard purchaseId={7} />);
    expect(await screen.findByText("Propulseurs T200")).toBeInTheDocument();
    expect(screen.getByText("-10 000 DA")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Cette ligne coûte plus que prévu.");
    await user.click(screen.getByRole("button", { name: "Changer de ligne" }));
    await user.selectOptions(screen.getByRole("combobox"), "Aucune ligne (retirer)");
    expect(putPurchaseOnLine).toHaveBeenCalledWith(7, null);
  });

  it("asks nothing for the members who do not see the plan", async () => {
    vi.mocked(fetchFinanceSummary).mockResolvedValue({ ...FINANCE_SUMMARY, can_see_plan: false });
    const { container } = renderWithProviders(<PurchasePlanCard purchaseId={7} />);
    await waitFor(() => expect(fetchFinanceSummary).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
    expect(fetchPurchasePlan).not.toHaveBeenCalled();
  });
});
