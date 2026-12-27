import { expect, test, type Browser } from "@playwright/test";
import { DEMO, FRONTEND_URL, sessionFile, type DemoPerson } from "./support/env";
import { waitForEmail } from "./support/mailbox";

// Decided with the user on 26/12/2026 (it replaces the rights of decision D-011): only the admins (Leila, added
// by e2e_reset), the members of Operations and the project managers open Finance; the admins manage the money.
// An order becomes an expense when it is delivered. seed_demo: the "Plaque aluminium 5 mm" is ordered
// (10 000 DA) for the Chassis & Ergonomics department; Lina manages the project [DEMO] EV 2027 of
// the Formula Student team, above it.

const PLATE = "Plaque aluminium 5 mm";
const CHASSIS = "Chassis & Ergonomics";

async function pageOf(browser: Browser, person: DemoPerson) {
  return (await browser.newContext({ storageState: sessionFile(person) })).newPage();
}

test("an admin sets a budget; a delivered order becomes its expense, and going over it tells her", async ({
  browser,
}) => {
  // Leila, an admin, gives the department a budget smaller than the plate already ordered.
  const leila = await pageOf(browser, "leila");
  await leila.goto("/fr/finance");
  await leila.getByRole("button", { name: "Nouveau budget" }).click();
  await leila.getByLabel("Unité").selectOption({ label: CHASSIS });
  await leila.getByLabel("Montant alloué (DA)").fill("9000");
  await leila.getByLabel("Notes").fill("Budget de test (E2E)");
  await leila.getByRole("button", { name: "Créer le budget" }).click();
  const row = leila.getByRole("listitem").filter({ has: leila.getByRole("link", { name: CHASSIS }) });
  await expect(row).toContainText("0 DA dépensés sur 9 000 DA");
  await expect(row).toContainText("Sera dépassé"); // the plate is committed: 10 000 DA
  await row.getByRole("link", { name: CHASSIS }).click();
  await expect(leila.getByRole("heading", { level: 1, name: CHASSIS })).toBeVisible();
  const committed = leila.getByRole("heading", { name: "Commandes en cours" }).locator("xpath=ancestor::section[1]");
  await expect(committed).toContainText(PLATE);
  await expect(committed).toContainText("10 000 DA");
  const budgetUrl = leila.url();

  // Mehdi receives the plate: its 10 000 DA become an expense of the department.
  const mehdi = await pageOf(browser, "mehdi");
  await mehdi.goto("/fr/purchasing");
  await mehdi.getByRole("link", { name: PLATE }).click();
  await mehdi.getByRole("button", { name: "Marquer comme livrée" }).click();
  const since = Date.now();
  await mehdi.getByRole("button", { name: "Confirmer la livraison" }).click();
  await expect(mehdi.getByText(/^Livrée le .+ : la pièce est en stock\.$/)).toBeVisible();
  const purchaseUrl = mehdi.url();

  // Leila is told, by e-mail and in the ERP; the budget is now exceeded.
  const email = await waitForEmail(DEMO.leila.email, since, CHASSIS);
  expect(email).toContain(`${FRONTEND_URL}/fr/finance/budgets/`);
  await leila.goto("/fr/notifications");
  await expect(leila.getByRole("main")).toContainText(`Budget dépassé : ${CHASSIS}`);
  await leila.goto(budgetUrl);
  const summary = leila.getByRole("heading", { level: 1, name: CHASSIS }).locator("xpath=ancestor::section[1]");
  await expect(summary).toContainText("Dépassé");
  await expect(summary).toContainText("10 000 DA");
  const expenses = leila.getByRole("heading", { name: "Dépenses" }).locator("xpath=ancestor::section[1]");
  await expect(expenses.getByRole("link", { name: PLATE })).toBeVisible();

  // She notes the supplier's invoice from the purchase's page.
  await leila.goto(purchaseUrl);
  const finance = leila.getByRole("heading", { name: "Finance" }).locator("xpath=ancestor::section[1]");
  await finance.getByRole("button", { name: "Noter la facture" }).click();
  await finance.getByLabel("Référence").fill("F-E2E-001");
  await finance.getByRole("button", { name: "Noter la facture" }).click();
  await expect(finance).toContainText("Facture F-E2E-001");

  // Lina, project manager in the Formula Student team, sees it; Rayan, a member, sees no budget.
  // She is told too: opening the alert leads to the budget (and marks it read).
  const lina = await pageOf(browser, "lina");
  await lina.goto("/fr/notifications");
  await lina
    .getByRole("main")
    .getByRole("link", { name: new RegExp(`Budget dépassé : ${CHASSIS}`) })
    .click();
  await expect(lina.getByRole("heading", { level: 1, name: CHASSIS })).toBeVisible();
  await lina.goto("/fr/finance");
  await expect(lina.getByRole("listitem").filter({ has: lina.getByRole("link", { name: CHASSIS }) })).toContainText(
    "Dépassé",
  );
  // Nor do the treasurer (Nadia) and the Team Manager (Omar): Finance is not in their menu either.
  for (const person of ["rayan", "nadia", "omar"] as const) {
    const page = await pageOf(browser, person);
    await page.goto("/fr/finance");
    await expect(page.getByText("Les budgets ne sont pas visibles pour toi")).toBeVisible();
    await expect(page.getByRole("link", { name: "Achats", exact: true }).first()).toBeVisible();
    await expect(
      page.getByRole("navigation", { name: "Navigation principale" }).getByRole("link", { name: "Finance" }),
    ).toHaveCount(0);
  }
});

test("Operations follow the sponsors; a member in charge sees theirs without the amounts, the others none", async ({
  browser,
}) => {
  const mehdi = await pageOf(browser, "mehdi");
  await mehdi.goto("/fr/finance/sponsors");
  // The empty table offers the same button.
  await mehdi.getByRole("button", { name: "Ajouter un sponsor" }).first().click();
  const form = mehdi.locator("form", { has: mehdi.getByRole("button", { name: "Ajouter le sponsor" }) });
  await form.getByLabel("Nom de l'entreprise").fill("Pneus Exemple (E2E)");
  await form.getByRole("checkbox", { name: "Finances" }).check();
  await form.getByLabel("Montant d'argent").fill("70000");
  await form.getByRole("combobox", { name: "Pack" }).selectOption("V8");
  await form.getByRole("combobox", { name: "Statut" }).selectOption({ label: "Confirmé" });
  await form.getByLabel("E-mail", { exact: true }).fill("pneus@example.invalid");
  await form.getByRole("combobox", { name: "Responsable" }).selectOption({ label: "Rayan Demo" });
  await form.getByRole("button", { name: "Ajouter le sponsor" }).click();
  const row = mehdi.getByRole("row", { name: /Pneus Exemple \(E2E\)/ });
  await expect(row).toContainText("Confirmé");
  await expect(row).toContainText("70 000 DA");
  await expect(row).toContainText("pneus@example.invalid");
  await expect(mehdi.getByRole("table", { name: "Totaux par pack" }).getByRole("row", { name: /^V8/ })).toContainText(
    "70 000 DA",
  );
  const download = mehdi.waitForEvent("download");
  await mehdi.getByRole("button", { name: "Exporter en Excel" }).click();
  expect((await download).suggestedFilename()).toMatch(/^sponsors-.+\.xlsx$/);

  // A sixth pack, which the sponsors may then have.
  await mehdi.getByRole("button", { name: "Ajouter un pack" }).click();
  await mehdi.getByLabel("Nom du pack").fill("V16");
  await mehdi.getByRole("button", { name: "Ajouter le pack" }).click();
  await expect(mehdi.getByRole("button", { name: "Modifier le pack V16" })).toBeVisible();
  await expect(mehdi.getByRole("combobox", { name: "Pack" }).getByRole("option", { name: "V16" })).toHaveCount(1);

  // Rayan, a member of another department, is told that he follows it: contact yes, amounts no.
  const rayan = await pageOf(browser, "rayan");
  await rayan.goto("/fr/notifications");
  await rayan
    .getByRole("main")
    .getByRole("link", { name: /Pneus Exemple \(E2E\)/ })
    .click();
  await expect(rayan.getByRole("heading", { level: 1, name: "Pneus Exemple (E2E)" })).toBeVisible();
  await expect(rayan.getByRole("main")).toContainText("pneus@example.invalid");
  await expect(rayan.getByRole("main")).not.toContainText("70 000");
  await expect(rayan.getByRole("button", { name: "Modifier" })).toHaveCount(0);

  for (const person of ["lina", "nadia"] as const) {
    const page = await pageOf(browser, person);
    await page.goto("/fr/finance/sponsors");
    await expect(page.getByText(/^Les sponsors sont réservés aux Opérations et aux admins/)).toBeVisible();
    await expect(page.getByText("Pneus Exemple (E2E)")).toHaveCount(0);
  }
});
