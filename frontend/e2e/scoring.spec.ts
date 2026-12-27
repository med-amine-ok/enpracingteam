import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

const RESTRICTED_HINT = /restreint|restricted|accès refusé|access denied|autorisé|unauthorized/i;

test.describe("Confidential FCSS Scoring workspace (/scoring)", () => {
  test("hides every scoring screen behind a plain 404 for ordinary members (Policy D-3)", async ({ browser }) => {
    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();

    for (const path of [
      "/fr/scoring",
      "/fr/scoring/runs",
      "/fr/scoring/formulas",
      "/fr/scoring/data",
      "/fr/scoring/time-inputs",
      "/fr/scoring/audit",
    ]) {
      await rayan.goto(path);
      await expect(rayan.getByTestId("scoring-not-found")).toBeVisible();
      await expect(rayan.getByRole("heading", { name: "Page introuvable" })).toBeVisible();
      const visibleText = await rayan.locator("main").innerText();
      expect(visibleText).not.toMatch(RESTRICTED_HINT);
    }
    await expect(rayan.getByRole("link", { name: /Notation saison/ })).toHaveCount(0);
  });

  test("hides confidential FCSS scoring even from non-ranking leadership roles like Team Manager (Policy D-3)", async ({
    browser,
  }) => {
    const omar = await (await browser.newContext({ storageState: sessionFile("omar") })).newPage();

    await omar.goto("/fr/scoring");
    await expect(omar.getByTestId("scoring-not-found")).toBeVisible();
    await expect(omar.getByRole("heading", { name: "Page introuvable" })).toBeVisible();
    const visibleText = await omar.locator("main").innerText();
    expect(visibleText).not.toMatch(RESTRICTED_HINT);
  });

  test("lets an authorized Ranking Admin browse Dashboard, Time Inputs, Formulas, Runs, and Audit", async ({
    browser,
  }) => {
    const nadia = await (await browser.newContext({ storageState: sessionFile("nadia") })).newPage();

    await nadia.goto("/fr/scoring");
    await expect(nadia.getByRole("heading", { level: 1, name: "Tableau de bord de notation" })).toBeVisible();

    const tabs = nadia.getByRole("navigation", { name: "Pages de l'espace de notation" });
    await tabs.getByRole("link", { name: "Facteurs temps" }).click();
    await expect(nadia.getByRole("heading", { level: 1, name: "Facteurs temps calculés" })).toBeVisible();

    await tabs.getByRole("link", { name: "Formules" }).click();
    await expect(nadia.getByRole("heading", { level: 1 })).toBeVisible();

    await tabs.getByRole("link", { name: "Calculs" }).click();
    await expect(nadia.getByRole("heading", { level: 1 })).toBeVisible();

    await tabs.getByRole("link", { name: "Journal d'audit" }).click();
    await expect(nadia.getByRole("heading", { level: 1 })).toBeVisible();
  });
});
