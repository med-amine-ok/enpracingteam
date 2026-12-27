import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

test.describe("Subsystems Explorer (/subsystems)", () => {
  test.use({ storageState: sessionFile("lina") });

  test("browses subsystems tree and inspects HV Battery & BMS detail, steps, and members", async ({ page }) => {
    await page.goto("/fr/subsystems");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

    const bmsLink = page.getByRole("link", { name: /HV Battery & BMS/ }).first();
    await expect(bmsLink).toBeVisible();
    await bmsLink.click();

    await expect(page.getByRole("heading", { level: 1, name: /HV Battery & BMS/ })).toBeVisible();
    await expect(page.getByText(/Lina Demo/).first()).toBeVisible();
  });
});
