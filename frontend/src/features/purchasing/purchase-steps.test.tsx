import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithProviders } from "@/test/render";
import { PurchaseProgress, PurchaseSteps } from "./purchase-steps";

describe("PurchaseSteps", () => {
  it("marks the steps behind as done and the current one", () => {
    renderWithProviders(<PurchaseSteps status="a_commander" />);
    const steps = within(screen.getByRole("list", { name: "Étapes de la demande" })).getAllByRole("listitem");
    expect(steps).toHaveLength(5);
    expect(steps.map((step) => step.textContent?.includes("(fait)"))).toEqual([true, true, false, false, false]);
    expect(steps.map((step) => step.getAttribute("aria-current"))).toEqual([null, null, "step", null, null]);
  });

  it("has every step behind a delivered request, and none for a cancelled one", () => {
    const { unmount } = renderWithProviders(<PurchaseSteps status="livre" />);
    expect(screen.getAllByText("(fait)")).toHaveLength(5);
    unmount();
    renderWithProviders(<PurchaseSteps status="annule" />);
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });
});

describe("PurchaseProgress", () => {
  it("never draws the progress in red: blue under way, green once done", () => {
    const { container } = renderWithProviders(<PurchaseProgress status="a_commander" />);
    expect(screen.getByText("À commander")).toBeInTheDocument();
    expect(container.querySelectorAll(".bg-green")).toHaveLength(2);
    expect(container.querySelectorAll(".bg-progress")).toHaveLength(1);
    expect(container.querySelector(".bg-red")).toBeNull();
  });
});
