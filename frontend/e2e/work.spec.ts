import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

const WO_TITLE = "Étude faisceau HV (E2E Phase 7)";

test.describe("Work management operational workflow (/work)", () => {
  test("member proposes a Work Order, never sees budget or scoring fields, and navigates operational tabs", async ({
    browser,
  }) => {
    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();

    await rayan.goto("/fr/work");
    await expect(
      rayan.getByRole("navigation", { name: "Pages du module Travaux" }).getByRole("link", { name: "Tableau de bord" }),
    ).toBeVisible();
    // Confidentiality (spec §2.1): ordinary member never sees Ranking Data tab or scoring workspace.
    await expect(rayan.getByRole("link", { name: /Données de classement/ })).toHaveCount(0);

    await rayan.goto("/fr/work/orders/new");
    const deptSelect = rayan.getByLabel("Département");
    await expect(deptSelect).toBeVisible();
    const firstOptionValue = await deptSelect.locator("option:not([disabled])").first().getAttribute("value");
    if (firstOptionValue) {
      await deptSelect.selectOption(firstOptionValue);
    }
    await rayan.getByLabel("Titre").fill(WO_TITLE);
    await rayan.getByRole("button", { name: /Soumettre la proposition|Créer/ }).click();

    await expect(rayan.getByRole("heading", { level: 1, name: WO_TITLE })).toBeVisible();
    // Member never sees budget tier or credit plan allocation on a Work Order they do not head.
    await expect(rayan.getByText(/Budget de points|Budget en points/)).toHaveCount(0);

    // Status history renders inside the Activity tab.
    await rayan.getByRole("tab", { name: "Activité" }).click();
    await expect(rayan.getByRole("heading", { name: "Historique des statuts" })).toBeVisible();
  });

  test("member browses My Work, Dependencies, and Blockers hub cleanly", async ({ browser }) => {
    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();

    await rayan.goto("/fr/work/my");
    await expect(rayan.getByRole("heading", { level: 1 })).toBeVisible();

    await rayan.goto("/fr/work/dependencies");
    await expect(rayan.getByRole("heading", { level: 1 })).toBeVisible();

    await rayan.goto("/fr/work/blockers");
    await expect(rayan.getByRole("heading", { level: 1 })).toBeVisible();
  });
});
