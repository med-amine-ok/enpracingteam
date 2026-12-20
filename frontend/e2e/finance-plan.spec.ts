import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

test.describe("2027 Detailed Procurement Budget Plan (/finance/plan)", () => {
  test("renders the detailed procurement budget plan screen cleanly for treasurer and members", async ({ browser }) => {
    const nadia = await (await browser.newContext({ storageState: sessionFile("nadia") })).newPage();
    await nadia.goto("/fr/finance/plan");
    await expect(nadia.getByRole("heading", { level: 1 })).toBeVisible();

    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();
    await rayan.goto("/fr/finance/plan");
    await expect(rayan.getByRole("heading", { level: 1 })).toBeVisible();
  });
});
