import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMembers } from "@/features/members/api";
import { fetchDeliverables } from "@/features/workflow/api";
import { deliverable } from "@/features/workflow/hub/hub-fixtures";
import { ApiError } from "@/lib/api/errors";
import { me, member, stockItem, stockMovement } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import {
  addToStock,
  changeStockLine,
  countStock,
  createStockLine,
  fetchJournal,
  fetchStock,
  fetchStockItem,
  fetchStockSummary,
  giveBackToStock,
  takeFromStock,
  type StockItemDetail,
  type StockSummary,
} from "./api";
import { DeliverableStock, JournalPage } from "./journal-page";
import { NewStockLine } from "./new-stock-line";
import { StockItemView } from "./stock-item-view";
import { StockPage } from "./stock-page";
import { StockGauge } from "./stock-parts";

const router = { push: vi.fn() };

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id: "1" }),
}));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => router,
}));
vi.mock("@/features/auth/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/auth/api")>()),
  fetchMe: vi.fn(),
}));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchMembers: vi.fn(),
}));
vi.mock("@/features/workflow/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/workflow/api")>()),
  fetchDeliverables: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  fetchStock: vi.fn(),
  fetchStockItem: vi.fn(),
  fetchStockSummary: vi.fn(),
  fetchJournal: vi.fn(),
  createStockLine: vi.fn(),
  changeStockLine: vi.fn(),
  takeFromStock: vi.fn(),
  giveBackToStock: vi.fn(),
  addToStock: vi.fn(),
  countStock: vi.fn(),
}));

const RAYAN = { id: 2, first_name: "Rayan", last_name: "Demo" };
const BOLTS = stockItem(1, "Vis M8 × 30");
const SHRINK = stockItem(2, "Gaine thermorétractable 6 mm", {
  part: { ...BOLTS.part, id: 202, name: "Gaine thermorétractable 6 mm", category: "low_voltage", reference: "" },
  location: "Armoire électronique",
  quantity_available: 2,
  min_threshold: 2,
  is_low: true,
});
const EMPTY = stockItem(3, "Câble silicone 2,5 mm²", {
  quantity_available: 0,
  min_threshold: 2,
  is_low: true,
  location: "",
});

function summary(overrides: Partial<StockSummary> = {}): StockSummary {
  return { lines: 3, low: 2, can_manage: false, can_take: true, ...overrides };
}

describe("StockPage", () => {
  beforeEach(() => {
    vi.mocked(fetchStock).mockReset().mockResolvedValue([SHRINK, EMPTY, BOLTS]);
    vi.mocked(fetchStockSummary).mockResolvedValue(summary());
  });

  it("shows each line: the part, its place, how many are left, low and empty ones marked", async () => {
    renderWithProviders(<StockPage />);
    const bolts = (await screen.findByRole("link", { name: "Vis M8 × 30" })).closest("li")!;
    expect(screen.getByRole("link", { name: "Vis M8 × 30" })).toHaveAttribute("href", "/fr/stock/1");
    expect(bolts).toHaveTextContent("Atelier · ISO 4017");
    expect(bolts).toHaveTextContent("Atelier — bac A3");
    expect(bolts).toHaveTextContent("20");
    expect(bolts).toHaveTextContent("seuil 5");
    expect(within(bolts).queryByText("Bas")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Gaine thermorétractable 6 mm" }).closest("li")).toHaveTextContent("Bas");
    const empty = screen.getByRole("link", { name: "Câble silicone 2,5 mm²" }).closest("li")!;
    expect(empty).toHaveTextContent("Épuisé");
    expect(empty).toHaveTextContent("Emplacement non précisé");
    expect(screen.queryByRole("link", { name: "Nouvelle ligne" })).not.toBeInTheDocument();
  });

  it("shows the low lines only, searches without accents and filters by category", async () => {
    const user = userEvent.setup();
    renderWithProviders(<StockPage />);
    await user.click(await screen.findByRole("button", { name: /^Sous le seuil\s*2$/ }));
    expect(fetchStock).toHaveBeenLastCalledWith({ low: true });
    await user.click(screen.getByRole("button", { name: /^Toutes\s*3$/ }));
    expect(fetchStock).toHaveBeenLastCalledWith({});
    await user.type(screen.getByRole("searchbox", { name: "Rechercher" }), "gaine thermo");
    await waitFor(() => expect(screen.queryByRole("link", { name: "Vis M8 × 30" })).not.toBeInTheDocument());
    await user.clear(screen.getByRole("searchbox", { name: "Rechercher" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "Catégorie" }), "workshop");
    await waitFor(() =>
      expect(screen.queryByRole("link", { name: "Gaine thermorétractable 6 mm" })).not.toBeInTheDocument(),
    );
    expect(screen.getByRole("link", { name: "Vis M8 × 30" })).toBeInTheDocument();
  });

  it("offers a new line to the stock managers", async () => {
    vi.mocked(fetchStockSummary).mockResolvedValue(summary({ can_manage: true }));
    renderWithProviders(<StockPage />);
    expect(await screen.findByRole("link", { name: "Nouvelle ligne" })).toHaveAttribute("href", "/fr/stock/new");
    expect(screen.getByRole("link", { name: "Journal" })).toHaveAttribute("href", "/fr/stock/movements");
  });
});

describe("StockGauge", () => {
  it("is amber at the threshold or below, green above, and full at three times the threshold", () => {
    const { container, unmount } = renderWithProviders(<StockGauge quantity={3} threshold={4} low />);
    expect(container.querySelector(".bg-amber")).toHaveStyle({ width: "25%" });
    expect(container.querySelector(".bg-racing")).toBeNull();
    unmount();
    const enough = renderWithProviders(<StockGauge quantity={40} threshold={5} low={false} />);
    expect(enough.container.querySelector(".bg-green")).toHaveStyle({ width: "100%" });
  });

  it("is not drawn for a line without a threshold", () => {
    renderWithProviders(<StockGauge quantity={12} threshold={0} low={false} />);
    expect(screen.queryByTestId("stock-gauge")).not.toBeInTheDocument();
  });
});

describe("StockItemView", () => {
  function show(item: StockItemDetail, manage: boolean) {
    vi.mocked(fetchStockItem).mockResolvedValue(item);
    vi.mocked(fetchStockSummary).mockResolvedValue(summary({ can_manage: manage }));
    return renderWithProviders(<StockItemView />);
  }

  async function header() {
    return (await screen.findByRole("heading", { level: 1 })).closest("section")!;
  }

  beforeEach(() => {
    vi.mocked(fetchMe).mockResolvedValue(me({ id: 2, first_name: "Rayan", last_name: "Demo" }));
    vi.mocked(fetchMembers).mockResolvedValue([member(2, "Rayan", "Demo")]);
    vi.mocked(fetchDeliverables).mockResolvedValue([deliverable(7, "Câbler le BMS")]);
  });

  it("shows how many are left and the history, and lets every member ask for a purchase", async () => {
    show(
      stockItem(1, "Vis M8 × 30", {
        quantity_available: 12,
        movements: [
          stockMovement(3, {
            movement_type: "out",
            quantity: 8,
            change: -8,
            handed_to: RAYAN,
            notes: "Pour le boîtier",
          }),
          stockMovement(2, { movement_type: "adjustment", quantity: -1, change: -1, notes: "Une vis abîmée" }),
          stockMovement(1, { purchase_request_id: 5 }),
          stockMovement(4, {
            movement_type: "out",
            quantity: 2,
            change: -2,
            deliverable: { id: 9, code: "D-9", title: "Boîtier du pack" },
          }),
        ],
      }),
      false,
    );
    const block = await header();
    expect(block).toHaveTextContent("12");
    expect(block).toHaveTextContent("seuil 5");
    expect(within(block).getByRole("link", { name: "Demander l'achat" })).toHaveAttribute(
      "href",
      "/fr/purchasing/requests/new?part=201",
    );
    // Not a manager (once the rights are known): takes parts in their own name, and nothing else.
    await waitFor(() => expect(block).toHaveTextContent("Les pièces sortent à votre nom."));
    expect(within(block).getAllByRole("button")).toEqual([
      within(block).getByRole("button", { name: "Sortir des pièces" }),
    ]);
    const history = screen.getByRole("heading", { name: "Historique" }).closest("section")!;
    const items = within(history).getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("-8 sortie enregistrée par Mehdi Demo · remise à Rayan Demo");
    // An exit of before the work orders keeps the name of its task, without a link.
    expect(within(items[3]).getByRole("link", { name: "Livrable D-9 — Boîtier du pack" })).toHaveAttribute(
      "href",
      "/fr/work/deliverables/9",
    );
    expect(items[0]).toHaveTextContent("« Pour le boîtier »");
    expect(items[1]).toHaveTextContent("-1 inventaire par Mehdi Demo");
    expect(items[2]).toHaveTextContent("+20 entrée enregistrée par Mehdi Demo");
    expect(within(items[2]).getByRole("link", { name: "Voir la demande d'achat" })).toHaveAttribute(
      "href",
      "/fr/purchasing/requests/5",
    );
  });

  it("lets a member take parts out in their own name only", async () => {
    const user = userEvent.setup();
    const taken = stockMovement(9, {
      movement_type: "out",
      quantity: 3,
      change: -3,
      moved_by: RAYAN,
      handed_to: RAYAN,
    });
    vi.mocked(takeFromStock).mockResolvedValue(
      stockItem(1, "Vis M8 × 30", { quantity_available: 17, held_by_viewer: 3, movements: [taken] }),
    );
    show(BOLTS, false);
    await user.click(await within(await header()).findByRole("button", { name: "Sortir des pièces" }));
    const name = screen.getByRole("textbox", { name: "Remise à" });
    await waitFor(() => expect(name).toHaveValue("Rayan Demo"));
    expect(name).toHaveAttribute("readonly");
    expect(screen.queryByRole("combobox", { name: "Remise à" })).not.toBeInTheDocument();
    await user.type(name, "Mehdi");
    expect(name).toHaveValue("Rayan Demo");
    const quantity = screen.getByRole("spinbutton", { name: "Quantité (disponible : 20)" });
    await user.clear(quantity);
    await user.type(quantity, "3");
    await user.click(screen.getByRole("button", { name: "Enregistrer la sortie" }));
    expect(takeFromStock).toHaveBeenLastCalledWith(1, { quantity: 3, deliverable_id: null, notes: "" });
  });

  it("lets a member put back what they took, and no more", async () => {
    const user = userEvent.setup();
    vi.mocked(giveBackToStock).mockResolvedValue(BOLTS);
    const back = stockMovement(9, { quantity: 1, change: 1, moved_by: RAYAN, handed_to: RAYAN });
    const taken = stockMovement(8, {
      movement_type: "out",
      quantity: 4,
      change: -4,
      moved_by: RAYAN,
      handed_to: RAYAN,
    });
    show(stockItem(1, "Vis M8 × 30", { held_by_viewer: 3, movements: [back, taken] }), false);
    const block = await header();
    expect(block).toHaveTextContent("Prises par vous et pas encore rendues : 3.");
    const items = within(screen.getByRole("heading", { name: "Historique" }).closest("section")!).getAllByRole(
      "listitem",
    );
    expect(items[0]).toHaveTextContent("+1 pièces rendues par Rayan Demo");
    expect(items[1]).toHaveTextContent("-4 pièces prises par Rayan Demo");
    expect(items[1]).not.toHaveTextContent("remise à");
    await user.click(await within(block).findByRole("button", { name: "Rendre des pièces" }));
    const quantity = screen.getByRole("spinbutton", { name: "Quantité rendue (à rendre : 3)" });
    await user.type(quantity, "4");
    expect(screen.getByRole("button", { name: "Enregistrer le retour" })).toBeDisabled();
    expect(screen.getByText("Entre 1 et 3 pièces.")).toBeInTheDocument();
    await user.clear(quantity);
    await user.type(quantity, "2");
    await user.click(screen.getByRole("button", { name: "Enregistrer le retour" }));
    expect(giveBackToStock).toHaveBeenCalledWith(1, { quantity: 2, notes: "" });
  });

  it("sends those who cannot take parts to a stock manager", async () => {
    vi.mocked(fetchStockItem).mockResolvedValue(BOLTS);
    vi.mocked(fetchStockSummary).mockResolvedValue(summary({ can_take: false }));
    renderWithProviders(<StockItemView />);
    const block = await header();
    await waitFor(() => expect(block).toHaveTextContent("demandez-la à un gestionnaire du stock"));
    expect(within(block).queryByRole("button")).not.toBeInTheDocument();
  });

  it("lets a manager take parts out, for a deliverable, handed to a member", async () => {
    const user = userEvent.setup();
    vi.mocked(takeFromStock).mockResolvedValue(stockItem(1, "Vis M8 × 30", { quantity_available: 12 }));
    show(BOLTS, true);
    await user.click(await within(await header()).findByRole("button", { name: "Sortir des pièces" }));
    const quantity = screen.getByRole("spinbutton", { name: "Quantité (disponible : 20)" });
    await user.clear(quantity);
    await user.type(quantity, "21");
    expect(screen.getByRole("button", { name: "Enregistrer la sortie" })).toBeDisabled();
    expect(screen.getByText("Entre 1 et 20 pièces.")).toBeInTheDocument();
    await user.clear(quantity);
    await user.type(quantity, "8");
    await screen.findByRole("option", { name: "Rayan Demo" });
    await user.selectOptions(screen.getByRole("combobox", { name: "Remise à" }), "2");
    await user.type(screen.getByRole("searchbox", { name: "Livrable (facultatif)" }), "bms");
    await user.click(await screen.findByRole("button", { name: /Câbler le BMS/ }));
    expect(fetchDeliverables).toHaveBeenLastCalledWith({
      search: "bms",
      status: "draft,ready,in_progress,submitted,revision_requested,validated",
    });
    await user.type(screen.getByRole("textbox", { name: "Remarques (facultatif)" }), "Pour le boîtier");
    await user.click(screen.getByRole("button", { name: "Enregistrer la sortie" }));
    expect(takeFromStock).toHaveBeenCalledWith(1, {
      quantity: 8,
      deliverable_id: 7,
      handed_to_id: 2,
      notes: "Pour le boîtier",
    });
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Enregistrer la sortie" })).not.toBeInTheDocument(),
    );
  });

  it("asks why for an entry and a count, and shows the difference before counting", async () => {
    const user = userEvent.setup();
    vi.mocked(addToStock).mockResolvedValue(BOLTS);
    vi.mocked(countStock).mockRejectedValue(new ApiError(400, "Le comptage correspond au stock : rien à ajuster."));
    show(BOLTS, true);
    await user.click(await within(await header()).findByRole("button", { name: "Entrée" }));
    await user.type(screen.getByRole("spinbutton", { name: "Quantité" }), "10");
    expect(screen.getByRole("button", { name: "Enregistrer l'entrée" })).toBeDisabled(); // no reason yet
    await user.type(screen.getByRole("textbox", { name: "D'où viennent les pièces ?" }), "Don d'un sponsor");
    await user.click(screen.getByRole("button", { name: "Enregistrer l'entrée" }));
    expect(addToStock).toHaveBeenCalledWith(1, { quantity: 10, notes: "Don d'un sponsor" });

    await user.click(await screen.findByRole("button", { name: "Inventaire" }));
    await user.type(screen.getByRole("spinbutton", { name: "Quantité comptée" }), "17");
    expect(screen.getByText("Écart : -3")).toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: "Pourquoi cet écart ?" }), "3 perdues");
    await user.click(screen.getByRole("button", { name: "Enregistrer l'inventaire" }));
    expect(countStock).toHaveBeenCalledWith(1, { counted: 17, notes: "3 perdues" });
    expect(await screen.findByRole("alert")).toHaveTextContent("Le comptage correspond au stock");
  });

  it("lets a manager change the place and the threshold", async () => {
    const user = userEvent.setup();
    vi.mocked(changeStockLine).mockResolvedValue(BOLTS);
    show(BOLTS, true);
    await user.click(await within(await header()).findByRole("button", { name: "Modifier" }));
    await user.clear(screen.getByRole("textbox", { name: "Emplacement" }));
    await user.type(screen.getByRole("textbox", { name: "Emplacement" }), "Atelier — bac B1");
    await user.clear(screen.getByRole("spinbutton", { name: "Seuil d'alerte" }));
    await user.type(screen.getByRole("spinbutton", { name: "Seuil d'alerte" }), "8");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(changeStockLine).toHaveBeenCalledWith(1, { location: "Atelier — bac B1", min_threshold: 8 });
  });

  it("cannot take from an empty line", async () => {
    show(EMPTY, true);
    expect(await within(await header()).findByRole("button", { name: "Sortir des pièces" })).toBeDisabled();
  });
});

describe("JournalPage and DeliverableStock", () => {
  beforeEach(() => {
    vi.mocked(fetchJournal)
      .mockReset()
      .mockResolvedValue([
        stockMovement(3, { movement_type: "out", quantity: 8, change: -8, handed_to: RAYAN }),
        stockMovement(1),
      ]);
  });

  it("lists the latest movements with their part, by kind or the viewer's own", async () => {
    const user = userEvent.setup();
    renderWithProviders(<JournalPage />);
    expect(await screen.findAllByRole("link", { name: "Vis M8 × 30" })).toHaveLength(2);
    expect(fetchJournal).toHaveBeenLastCalledWith({});
    await user.click(screen.getByRole("button", { name: "Sorties" }));
    expect(fetchJournal).toHaveBeenLastCalledWith({ type: "out" });
    await user.click(screen.getByRole("button", { name: "Les miens" }));
    expect(fetchJournal).toHaveBeenLastCalledWith({ type: "out", mine: true });
    expect(screen.getByRole("link", { name: "Journal" })).toHaveAttribute("aria-current", "page");
  });

  it("shows on a deliverable's page what was taken for it, and nothing when there is none", async () => {
    const { unmount } = renderWithProviders(<DeliverableStock deliverableId={7} />);
    expect(await screen.findByRole("heading", { name: "Pièces sorties du stock" })).toBeInTheDocument();
    expect(fetchJournal).toHaveBeenLastCalledWith({ deliverable: 7, type: "out" });
    unmount();
    vi.mocked(fetchJournal).mockResolvedValue([]);
    renderWithProviders(<DeliverableStock deliverableId={8} />);
    await waitFor(() => expect(fetchJournal).toHaveBeenLastCalledWith({ deliverable: 8, type: "out" }));
    expect(screen.queryByRole("heading", { name: "Pièces sorties du stock" })).not.toBeInTheDocument();
  });

  it("does not repeat the deliverable on its own page", async () => {
    vi.mocked(fetchJournal).mockResolvedValue([
      stockMovement(3, {
        movement_type: "out",
        quantity: 8,
        change: -8,
        deliverable: { id: 7, code: "D-7", title: "Câbler le BMS" },
      }),
    ]);
    renderWithProviders(<DeliverableStock deliverableId={7} />);
    const card = (await screen.findByRole("heading", { name: "Pièces sorties du stock" })).closest("section")!;
    expect(within(card).getByRole("link", { name: "Vis M8 × 30" })).toHaveAttribute("href", "/fr/stock/1");
    expect(card).not.toHaveTextContent("Câbler le BMS");
  });
});

describe("NewStockLine", () => {
  beforeEach(() => {
    vi.mocked(fetchStockSummary).mockResolvedValue({ lines: 1, low: 0, can_manage: true, can_take: true });
  });

  it("creates a line for a new part with the stock already there", async () => {
    const user = userEvent.setup();
    vi.mocked(createStockLine).mockResolvedValue(stockItem(4, "Colliers de serrage"));
    renderWithProviders(<NewStockLine />);
    await user.click(await screen.findByRole("button", { name: "Nouvelle pièce" }));
    await user.type(screen.getByRole("textbox", { name: "Nom de la pièce" }), "Colliers de serrage");
    await user.selectOptions(screen.getByRole("combobox", { name: "Catégorie" }), "workshop");
    await user.type(screen.getByRole("textbox", { name: "Emplacement" }), "Atelier — bac A1");
    await user.clear(screen.getByRole("spinbutton", { name: "Seuil d'alerte" }));
    await user.type(screen.getByRole("spinbutton", { name: "Seuil d'alerte" }), "20");
    await user.clear(screen.getByRole("spinbutton", { name: "Quantité déjà en stock" }));
    await user.type(screen.getByRole("spinbutton", { name: "Quantité déjà en stock" }), "100");
    await user.click(screen.getByRole("button", { name: "Créer la ligne" }));
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/stock/4"));
    expect(createStockLine).toHaveBeenCalledWith({
      new_part: { name: "Colliers de serrage", category: "workshop", reference: "" },
      location: "Atelier — bac A1",
      min_threshold: 20,
      initial_quantity: 100,
      notes: "",
    });
  });

  it("says what is missing", async () => {
    const user = userEvent.setup();
    vi.mocked(createStockLine).mockClear();
    renderWithProviders(<NewStockLine />);
    await user.click(await screen.findByRole("button", { name: "Créer la ligne" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Choisissez une pièce déjà connue");
    expect(createStockLine).not.toHaveBeenCalled();
  });
});
