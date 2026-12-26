import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { livery } from "@/lib/livery";
import { renderWithProviders } from "@/test/render";
import { Badge } from "./badge";
import { CarStage } from "./car-stage";
import { DataTable } from "./data-table";
import { EmptyState } from "./empty-state";
import { FilterBar } from "./filter-bar";
import { PageHeader } from "./page-header";
import { PageShell } from "./page-shell";
import { ProgressBar } from "./progress-bar";
import { StatStrip } from "./stat-strip";
import { StepTrack } from "./step-track";
import { TextArea } from "./text-area";
import { UnitMark } from "./unit-mark";

describe("ProgressBar", () => {
  it("tells its value, kept between 0 and 100", () => {
    const { rerender } = renderWithProviders(<ProgressBar value={41.6} label="Avancement" />);
    const bar = () => screen.getByRole("progressbar", { name: "Avancement" });
    expect(bar()).toHaveAttribute("aria-valuenow", "42");
    rerender(<ProgressBar value={130} label="Avancement" />);
    expect(bar()).toHaveAttribute("aria-valuenow", "100");
    rerender(<ProgressBar value={-5} label="Avancement" />);
    expect(bar()).toHaveAttribute("aria-valuenow", "0");
  });

  it("is never red: blue on the way, green only once all is done", () => {
    const { rerender } = renderWithProviders(<ProgressBar value={5} label="Avancement" />);
    const fill = () => screen.getByRole("progressbar").firstElementChild;
    for (const value of [5, 49, 74, 99.6]) {
      rerender(<ProgressBar value={value} label="Avancement" />);
      expect(fill()).toHaveClass("bg-progress");
    }
    rerender(<ProgressBar value={100} label="Avancement" />);
    expect(fill()).toHaveClass("bg-green");
  });
});

describe("StatStrip", () => {
  it("lists its figures, and makes a link of those that lead somewhere", () => {
    renderWithProviders(
      <StatStrip
        label="Mes chiffres"
        stats={[
          { key: "open", label: "Ouverts", value: 6, hint: "Pas encore validés" },
          { key: "late", label: "En retard", value: 2, tone: "danger", href: "/work/my" },
        ]}
      />,
    );
    const list = screen.getByRole("list", { name: "Mes chiffres" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(2);
    expect(within(list).getAllByRole("link")).toHaveLength(1);
    expect(within(list).getByRole("link", { name: /En retard/ })).toHaveAttribute("href", "/fr/work/my");
  });
});

describe("DataTable", () => {
  it("stays a table with named columns, and names the values for the phone's cards", () => {
    renderWithProviders(
      <DataTable
        label="Pièces"
        rows={[{ id: 1, name: "Vis M8", quantity: 80 }]}
        rowKey={(row) => row.id}
        columns={[
          { key: "name", header: "Pièce", cell: (row) => row.name },
          { key: "quantity", header: "Quantité", numeric: true, cell: (row) => row.quantity },
          { key: "open", header: "Ouvrir", hiddenHeader: true, cell: () => <button type="button">Voir</button> },
        ]}
      />,
    );
    const table = screen.getByRole("table", { name: "Pièces" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent),
    ).toEqual(["Pièce", "Quantité", "Ouvrir"]);
    const [name, quantity, open] = within(table).getAllByRole("cell");
    expect(name).not.toHaveAttribute("data-label");
    expect(quantity).toHaveAttribute("data-label", "Quantité");
    expect(open).not.toHaveAttribute("data-label");
  });

  it("marks the rows that must stand out", () => {
    renderWithProviders(
      <DataTable
        label="Ordres"
        rows={[1, 2]}
        rowKey={(row) => row}
        rowProps={(row) => (row === 2 ? { className: "outline-dashed", "data-proposal": true } : {})}
        columns={[{ key: "name", header: "Nom", cell: (row) => `Ordre ${row}` }]}
      />,
    );
    const [, official, proposal] = screen.getAllByRole("row");
    expect(official).not.toHaveAttribute("data-proposal");
    expect(proposal).toHaveAttribute("data-proposal", "true");
    expect(proposal).toHaveClass("outline-dashed");
  });
});

describe("FilterBar", () => {
  it("opens and closes its filters from one button, which counts those that are on", async () => {
    renderWithProviders(
      <FilterBar label="Filtres" active={2} search={<input aria-label="Rechercher" />}>
        <label>
          Statut <select />
        </label>
      </FilterBar>,
    );
    const button = screen.getByRole("button", { name: "Filtres (2)" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("textbox", { name: "Rechercher" })).toBeInTheDocument();
    await userEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(document.getElementById(button.getAttribute("aria-controls")!)).toContainElement(
      screen.getByRole("combobox", { name: "Statut" }),
    );
  });
});

describe("TextArea", () => {
  it("is named by its label and passes on what is typed", async () => {
    const onChange = vi.fn();
    renderWithProviders(<TextArea label="Motif" maxLength={3} onChange={(event) => onChange(event.target.value)} />);
    await userEvent.type(screen.getByRole("textbox", { name: "Motif" }), "abcd");
    expect(onChange).toHaveBeenLastCalledWith("abc");
  });
});

describe("StepTrack", () => {
  it("says the steps in words and draws one light each, none of them red", () => {
    renderWithProviders(<StepTrack done={2} total={7} current="blocked" label="2 étapes sur 7" />);
    const track = screen.getByRole("img", { name: "2 étapes sur 7" });
    expect(track.children).toHaveLength(7);
    expect(track.querySelectorAll(".bg-green")).toHaveLength(2);
    expect(track.querySelectorAll(".bg-amber")).toHaveLength(1);
    expect(track.innerHTML).not.toContain("racing");
  });
});

describe("CarStage", () => {
  it("shows the department's own car, as decoration", () => {
    const { container } = renderWithProviders(<CarStage livery={livery("operations")}>Opérations</CarStage>);
    expect(screen.getByText("Opérations")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(container.querySelector("img")?.getAttribute("src")).toContain("alpine-car");
  });

  it("does without a car for the Bureau and the whole team", () => {
    const { container } = renderWithProviders(<CarStage livery={livery("team")}>Bureau</CarStage>);
    expect(container.querySelector("img")).toBeNull();
  });
});

describe("the smaller parts", () => {
  it("keep the title as the page's heading, with its actions", () => {
    renderWithProviders(
      <PageShell>
        <PageHeader title="Stock" eyebrow="Logistique">
          <button type="button">Nouvelle ligne</button>
        </PageHeader>
        <EmptyState title="Rien ici" text="Ajoutez une ligne." />
        <UnitMark color="#ff8000">Training</UnitMark>
        <Badge tone="danger">En retard</Badge>
      </PageShell>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Stock" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Nouvelle ligne" })).toBeInTheDocument();
    for (const text of ["Rien ici", "Ajoutez une ligne.", "Training", "En retard"]) {
      expect(screen.getByText(text)).toBeInTheDocument();
    }
  });
});
