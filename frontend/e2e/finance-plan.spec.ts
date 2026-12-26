import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

test.describe("2027 Detailed Procurement Budget Plan (/finance/plan)", () => {
  test("renders the detailed procurement budget plan screen cleanly for the admins and the other members", async ({
    browser,
  }) => {
    const leila = await (await browser.newContext({ storageState: sessionFile("leila") })).newPage();
    await leila.goto("/fr/finance/plan");
    await expect(leila.getByRole("heading", { level: 1 })).toBeVisible();

    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();
    await rayan.goto("/fr/finance/plan");
    await expect(rayan.getByRole("heading", { level: 1 })).toBeVisible();
  });
});
