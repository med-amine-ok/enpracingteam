import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

test.describe("Engineering BOM workspace (/bom)", () => {
  test.use({ storageState: sessionFile("lina") });

  test("opens the BOM index and Rate Catalog without errors", async ({ page }) => {
    await page.goto("/fr/bom");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

    await page.goto("/fr/bom/rate-catalog");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  });
});
