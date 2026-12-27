import { expect, test, type Browser } from "@playwright/test";
import { DEMO, FRONTEND_URL, sessionFile, type DemoPerson } from "./support/env";
import { waitForEmail } from "./support/mailbox";

// seed_demo: Mehdi (logistics coordinator) manages the stock; its cable line has 5 coils, threshold 2,
// and the heat-shrink line is at its threshold. e2e_reset adds Samia, head of Operations, who also
// manages the stock. Decided with the user on 26/12/2026: every member takes parts out and puts them back, in
// their own name only; a stock manager hands them to anyone.

const CABLE = "Câble silicone 2,5 mm² (bobine de 10 m)";
const SHRINK = "Gaine thermorétractable 6 mm (rouleau)";

async function pageOf(browser: Browser, person: DemoPerson) {
  return (await browser.newContext({ storageState: sessionFile(person) })).newPage();
}

test("a stock manager takes parts out; the other managers are told when it runs low", async ({ browser }) => {
  const mehdi = await pageOf(browser, "mehdi");
  await mehdi.goto("/fr/stock");
  await mehdi.getByRole("link", { name: CABLE }).click();
  await expect(mehdi.getByRole("heading", { level: 1, name: CABLE })).toBeVisible();
  await mehdi.getByRole("button", { name: "Sortir des pièces" }).click();
  await mehdi.getByLabel("Quantité (disponible : 5)").fill("3");
  await mehdi.getByLabel("Remise à").selectOption({ label: DEMO.rayan.name });
  // The demo has no deliverable: the exit is recorded without one (src/features/stock/stock.test.tsx chooses one).
  await mehdi.getByLabel("Livrable (facultatif)").fill("boîtier");
  await expect(mehdi.getByText("Aucun livrable trouvé.")).toBeVisible();
  const since = Date.now();
  await mehdi.getByRole("button", { name: "Enregistrer la sortie" }).click();
  const history = mehdi.getByRole("heading", { name: "Historique" }).locator("xpath=ancestor::section[1]");
  await expect(history.getByRole("listitem").first()).toContainText(
    "-3 sortie enregistrée par Mehdi Demo · remise à Rayan Demo",
  );
  // The line's own block (the stock list just left stays in the page, hidden, for a quick way back).
  const line = mehdi.getByRole("heading", { level: 1, name: CABLE }).locator("xpath=ancestor::section[1]");
  await expect(line).toContainText("seuil 2");
  await expect(line.getByText("Bas", { exact: true })).toBeVisible(); // 2 left, threshold 2

  // Samia, the other stock manager, is told in the ERP and by e-mail.
  const email = await waitForEmail(DEMO.samia.email, since, CABLE);
  expect(email).toContain(`${FRONTEND_URL}/fr/stock/`);
  const samia = await pageOf(browser, "samia");
  await samia.goto("/fr/notifications");
  await expect(
    samia.getByText(`Stock bas : « ${CABLE} » (Armoire électronique (démo)) : il en reste 2, seuil 2.`),
  ).toBeVisible();
});

test("every member takes parts in their own name, puts them back, and can ask for a purchase of a low part", async ({
  browser,
}) => {
  const rayan = await pageOf(browser, "rayan");
  await rayan.goto("/fr/stock");
  await rayan.getByRole("button", { name: /Sous le seuil/ }).click();
  await rayan.getByRole("link", { name: SHRINK }).click();
  await expect(rayan.getByRole("heading", { level: 1, name: SHRINK })).toBeVisible();
  // Neither an entry nor a count: only the stock managers. The name of who takes the parts cannot be changed.
  await expect(rayan.getByText(/Les pièces sortent à votre nom/)).toBeVisible();
  await expect(rayan.getByRole("button", { name: "Inventaire" })).toHaveCount(0);
  await rayan.getByRole("button", { name: "Sortir des pièces" }).click();
  await expect(rayan.getByLabel("Remise à")).toHaveValue(DEMO.rayan.name);
  await expect(rayan.getByLabel("Remise à")).not.toBeEditable();
  await rayan.getByLabel("Quantité (disponible : 2)").fill("1");
  await rayan.getByRole("button", { name: "Enregistrer la sortie" }).click();
  const latest = rayan
    .getByRole("heading", { name: "Historique" })
    .locator("xpath=ancestor::section[1]")
    .getByRole("listitem")
    .first();
  await expect(latest).toContainText(`-1 pièces prises par ${DEMO.rayan.name}`);
  await rayan.getByRole("button", { name: "Rendre des pièces" }).click();
  await rayan.getByLabel(/^Quantité rendue/).fill("1");
  await rayan.getByRole("button", { name: "Enregistrer le retour" }).click();
  await expect(latest).toContainText(`+1 pièces rendues par ${DEMO.rayan.name}`);
  await rayan.getByRole("link", { name: "Demander l'achat" }).click();
  await expect(rayan.getByRole("heading", { level: 1, name: "Nouvelle demande d'achat" })).toBeVisible();
  await expect(rayan.getByRole("group", { name: "Quelle pièce ?" })).toContainText(SHRINK); // already chosen

  await rayan.goto("/ar/stock");
  await expect(rayan.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(rayan.getByRole("heading", { level: 1, name: "المخزون" })).toBeVisible();
  await expect(rayan.getByRole("link", { name: SHRINK }).locator("xpath=ancestor::li[1]")).toContainText("منخفض");
});
