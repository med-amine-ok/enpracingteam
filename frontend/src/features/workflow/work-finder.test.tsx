import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { findTask } from "@/features/work/api";
import { task } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { searchWork } from "./api";
import { WorkFinder } from "./work-finder";

const router = { push: vi.fn() };

vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => router,
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  findTask: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  searchWork: vi.fn(),
}));

const NOTHING = { work_orders: [], deliverables: [], milestones: [], blockers: [] };
const order = { id: 5, code: "WO-1", title: "Pack batterie", status: "active" as const };
const bms = { id: 7, code: "D-1", title: "Câbler le BMS", status: "ready" as const };
const pack = { id: 8, code: "D-10", title: "Boîtier du pack", status: "ready" as const };

async function search(words: string) {
  const user = userEvent.setup();
  renderWithProviders(<WorkFinder />);
  const box = screen.getByRole("searchbox", { name: "Chercher un ordre de travail ou un livrable" });
  await user.type(box, `${words}{Enter}`);
  return { user, box };
}

describe("WorkFinder", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(searchWork).mockResolvedValue(NOTHING);
    vi.mocked(findTask).mockResolvedValue(null);
  });

  it("opens the only work order or deliverable found", async () => {
    vi.mocked(searchWork).mockResolvedValue({ ...NOTHING, deliverables: [bms] });
    await search("câbler");
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/work/deliverables/7"));
    expect(searchWork).toHaveBeenCalledWith("câbler");
    expect(findTask).not.toHaveBeenCalled();
  });

  it("opens the one with this exact code, even when others contain it", async () => {
    vi.mocked(searchWork).mockResolvedValue({ ...NOTHING, deliverables: [bms, pack] });
    await search("d-1");
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/work/deliverables/7"));
  });

  it("lists them when there are several", async () => {
    vi.mocked(searchWork).mockResolvedValue({ ...NOTHING, work_orders: [order], deliverables: [pack] });
    const { user, box } = await search("pack");
    const list = within(await screen.findByRole("list", { name: "Résultats" }));
    expect(list.getByRole("link", { name: /Pack batterie/ })).toHaveAttribute("href", "/fr/work/orders/5");
    expect(list.getByRole("link", { name: /Boîtier du pack/ })).toHaveAttribute("href", "/fr/work/deliverables/8");
    expect(router.push).not.toHaveBeenCalled();
    await user.type(box, "{Escape}");
    expect(screen.queryByRole("list", { name: "Résultats" })).not.toBeInTheDocument();
  });

  it("still opens a task by its reference, while the Tasks page exists", async () => {
    vi.mocked(findTask).mockResolvedValue(task(7, "Ancienne tâche"));
    await search("ev27-007");
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/tasks/7"));
  });

  it("says when nothing matches", async () => {
    const { box } = await search("turbo");
    expect(
      await screen.findByText("Aucun ordre de travail ni livrable ne correspond à « turbo »."),
    ).toBeInTheDocument();
    expect(box).toHaveAttribute("aria-invalid", "true");
    expect(router.push).not.toHaveBeenCalled();
  });
});
