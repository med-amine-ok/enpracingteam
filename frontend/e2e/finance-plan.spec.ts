import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

/** One plan per season, started by an admin: nothing fills it on its own. */
test.describe("Budget plan of the season (/finance/plan)", () => {
  test("an admin starts the season's empty plan, the project manager fills their block, Operations only reads", async ({
    browser,
  }) => {
    const open = async (name: Parameters<typeof sessionFile>[0]) => {
      const page = await (await browser.newContext({ storageState: sessionFile(name) })).newPage();
      await page.goto("/fr/finance/plan");
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      return page;
    };

    const leila = await open("leila");
    await expect(leila.getByText("Pas encore de plan pour 2026-2027")).toBeVisible();
    await leila.getByRole("button", { name: "Commencer le plan" }).click();
    await leila.getByLabel("Projet du bloc Formula Student").selectOption({ label: "[DEMO] EV 2027" });
    await leila.getByRole("button", { name: "Créer le plan" }).click();
    await expect(leila.getByText("Aucune ligne budgétaire pour le moment.")).toBeVisible();

    const lina = await open("lina"); // the manager of the EV project: only the Formula Student block
    await expect(lina.getByRole("heading", { name: "Formula Student IC + EV" })).toBeVisible();
    await expect(lina.getByRole("heading", { name: "MATE ROV Pioneer" })).toHaveCount(0);
    await lina.getByRole("button", { name: "Ajouter une ligne" }).click();
    await lina.getByLabel("Catégorie", { exact: true }).fill("EV – Test");
    await lina.getByLabel("Nom de l'article").fill("Batterie de démonstration");
    await lina.getByLabel("Prix unitaire (DA)").fill("15000");
    await lina.getByRole("button", { name: "Ajouter la ligne" }).click();
    await expect(lina.getByRole("row", { name: /Batterie de démonstration/ })).toBeVisible();
    await expect(lina.getByRole("button", { name: "Préparer une saison" })).toHaveCount(0);

    const samia = await open("samia");
    await expect(samia.getByRole("row", { name: /Batterie de démonstration/ })).toBeVisible();
    await expect(samia.getByRole("button", { name: "Ajouter une ligne" })).toHaveCount(0);

    // Mehdi buys for the club: he puts the plate already ordered (10 000 DA) on that line, which has 5 000 DA left.
    const mehdi = await open("mehdi");
    await mehdi
      .getByRole("combobox", { name: "Ligne du plan pour Plaque aluminium 5 mm" })
      .selectOption({ label: "EV – Test · Batterie de démonstration" });
    const line = mehdi.getByRole("row", { name: /Batterie de démonstration/ });
    await expect(line).toContainText("1 achat");
    await expect(line.getByRole("cell").nth(2)).toHaveText("10 000 DA");
    await expect(line.getByRole("cell").nth(4)).toHaveText("5 000 DA");
    await line.getByText("1 achat").click();
    await line.getByRole("link", { name: /Plaque aluminium 5 mm/ }).click();
    const card = mehdi.getByRole("heading", { name: "Ligne du plan budgétaire" }).locator("xpath=ancestor::section[1]");
    await expect(card).toContainText("Batterie de démonstration");

    const rayan = await open("rayan"); // no finance rights: the page says so, without a line
    await expect(rayan.getByRole("row", { name: /Batterie de démonstration/ })).toHaveCount(0);
    await expect(rayan.getByLabel("Saison")).toHaveCount(0);
  });
});
