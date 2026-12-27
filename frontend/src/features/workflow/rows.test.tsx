import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchOrgUnits } from "@/features/members/api";
import { renderWithProviders } from "@/test/render";
import { deliverable } from "./hub/hub-fixtures";
import { DeliverableRow, isLate } from "./rows";

vi.mock("@/features/members/api", () => ({ fetchMembers: vi.fn(), fetchOrgUnits: vi.fn() }));

const PAST = "2020-01-10";

describe("isLate", () => {
  it("counts only the work its member still has to do", () => {
    for (const status of ["ready", "in_progress", "revision_requested"] as const) {
      expect(isLate(deliverable(1, "Pack", { status, effective_deadline: PAST }))).toBe(true);
    }
    for (const status of ["draft", "submitted", "validated", "cancelled"] as const) {
      expect(isLate(deliverable(1, "Pack", { status, effective_deadline: PAST }))).toBe(false);
    }
    expect(isLate(deliverable(1, "Pack", { effective_deadline: "2099-01-10" }))).toBe(false);
  });
});

describe("DeliverableRow", () => {
  beforeEach(() => {
    vi.mocked(fetchOrgUnits).mockResolvedValue([]);
  });

  it("says in words that it is late, and opens the deliverable", () => {
    renderWithProviders(<DeliverableRow item={deliverable(1, "Pack", { effective_deadline: PAST })} />);
    expect(screen.getByText("En retard")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "D-1 · Pack" })).toHaveAttribute("href", "/fr/work/deliverables/1");
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "40");
  });

  it("does not show a proposal like official work: no progress, its own badge", () => {
    renderWithProviders(<DeliverableRow item={deliverable(1, "Pack", { proposal_status: "pending_review" })} />);
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
    expect(screen.queryByText("En cours")).not.toBeInTheDocument();
    expect(screen.getByRole("listitem")).toHaveClass("outline-dashed");
  });
});
