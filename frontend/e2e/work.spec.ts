import { expect, test } from "@playwright/test";
import { DEMO, FRONTEND_URL, sessionFile } from "./support/env";
import { waitForEmail } from "./support/mailbox";

const CABLE = "Câble silicone 2,5 mm² (bobine de 10 m)"; // a stock line of seed_demo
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

  test("work orders are where the tasks were, and an old task address is not found", async ({ browser }) => {
    const lina = await (await browser.newContext({ storageState: sessionFile("lina") })).newPage();
    await lina.goto("/fr/projects");
    await expect(lina.getByRole("link", { name: "Ordres de travail", exact: true })).toBeVisible();
    await expect(lina.getByRole("link", { name: /^(Tâches|Mes tâches)/ })).toHaveCount(0);
    // By its title: a Part of it (welcome.spec.ts) names it too.
    const title = lina.getByRole("heading", { name: "[DEMO] EV 2027", exact: true });
    await lina.getByRole("link").filter({ has: title }).click();
    await expect(lina.getByRole("tab", { name: "Ordres de travail" })).toHaveAttribute("aria-selected", "true");
    await lina.getByRole("link", { name: "Petit travail" }).click();
    await expect(lina).toHaveURL(/\/fr\/work\/orders\/small-job\?project=\d+$/);

    for (const address of ["/fr/tasks", "/fr/tasks/7", "/fr/tasks/new?project=1"]) {
      await lina.goto(address);
      await expect(lina.getByRole("heading", { name: "Page introuvable" })).toBeVisible();
    }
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

  test("a small job reaches its person once, in the ERP and by e-mail; their comment reaches its author", async ({
    browser,
  }) => {
    const omar = await (await browser.newContext({ storageState: sessionFile("omar") })).newPage();
    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();
    const title = "Support de capteur (E2E notifications)";

    const since = Date.now();
    await omar.goto("/fr/work/orders/small-job");
    await omar.getByLabel("Titre").fill(title);
    await omar.getByLabel("Projet").selectOption({ label: "[DEMO] EV 2027" });
    await omar.getByLabel("Département").selectOption({ label: "Electronics" });
    await omar.getByLabel("Personne").selectOption({ label: DEMO.rayan.name });
    await omar.getByLabel("Date de début").fill("2030-01-07");
    await omar.getByLabel("Échéance").fill("2030-01-20");
    await omar.getByLabel("C’est terminé quand…").fill("Le capteur est fixé");
    await omar.getByRole("button", { name: "Créer et démarrer" }).click();
    await expect(omar.getByRole("heading", { level: 1, name: title })).toBeVisible();

    const email = await waitForEmail(DEMO.rayan.email, since, title);
    expect(email).toContain(`Omar Demo vous affecte au livrable « ${title} ».`);
    await rayan.goto("/fr/notifications");
    await expect(rayan.getByRole("link").filter({ hasText: title })).toHaveCount(1);
    await rayan.getByRole("link").filter({ hasText: title }).click();
    await expect(rayan.getByRole("heading", { level: 1 })).toContainText(title);
    expect(email).toContain(`${FRONTEND_URL}/fr/work/deliverables/${rayan.url().split("/").pop()}`);

    await rayan.getByLabel("Ajouter un commentaire").fill("Quelles vis ?");
    await rayan.getByRole("button", { name: "Publier" }).click();
    const comment = rayan.getByRole("listitem").filter({ hasText: "Quelles vis ?" });
    await expect(comment).toBeVisible();
    await omar.goto("/fr/notifications");
    await expect(omar.getByText(`Rayan Demo a commenté « ${title} » : « Quelles vis ? »`)).toBeVisible();

    // A part taken from the stock for it is listed on its page.
    const mehdi = await (await browser.newContext({ storageState: sessionFile("mehdi") })).newPage();
    await mehdi.goto("/fr/stock");
    await mehdi.getByRole("link", { name: CABLE }).click();
    await mehdi.getByRole("button", { name: "Sortir des pièces" }).click();
    await mehdi.getByLabel(/^Quantité \(disponible/).fill("1");
    await mehdi.getByLabel("Remise à").selectOption({ label: DEMO.rayan.name });
    await mehdi.getByLabel("Livrable (facultatif)").fill("Support de capteur");
    await mehdi.getByRole("button", { name: title }).click();
    await mehdi.getByRole("button", { name: "Enregistrer la sortie" }).click();
    await expect(mehdi.getByRole("link", { name: title })).toBeVisible();
    await rayan.reload();
    const taken = rayan.getByRole("heading", { name: "Pièces sorties du stock" }).locator("xpath=ancestor::section[1]");
    await expect(taken.getByRole("link", { name: CABLE })).toBeVisible();

    await comment.getByRole("button", { name: "Supprimer" }).click();
    await comment.getByRole("button", { name: "Confirmer la suppression" }).click();
    await expect(comment).toHaveCount(0);
  });

  test("the project manager, who heads no department, validates the work of their project without a quality mark", async ({
    browser,
  }) => {
    const omar = await (await browser.newContext({ storageState: sessionFile("omar") })).newPage();
    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();
    const lina = await (await browser.newContext({ storageState: sessionFile("lina") })).newPage(); // manages EV 2027
    const title = "Passe-câble (E2E revue)";

    await omar.goto("/fr/work/orders/small-job");
    await omar.getByLabel("Titre").fill(title);
    await omar.getByLabel("Projet").selectOption({ label: "[DEMO] EV 2027" });
    await omar.getByLabel("Département").selectOption({ label: "Electronics" });
    await omar.getByLabel("Personne").selectOption({ label: DEMO.rayan.name });
    await omar.getByLabel("Date de début").fill("2030-01-07");
    await omar.getByLabel("Échéance").fill("2030-01-20");
    await omar.getByLabel("C’est terminé quand…").fill("Le câble passe");
    await omar.getByRole("button", { name: "Créer et démarrer" }).click();
    await expect(omar.getByRole("heading", { level: 1, name: title })).toBeVisible();

    await rayan.goto("/fr/notifications");
    await rayan.getByRole("link").filter({ hasText: title }).click();
    await rayan.getByRole("button", { name: "Démarrer", exact: true }).click();
    await rayan.getByLabel("Lien", { exact: true }).fill("https://drive.example.invalid/photo");
    await rayan.getByLabel("Le travail répond aux critères d’acceptation").check();
    await rayan.getByRole("button", { name: "Soumettre", exact: true }).click();
    await expect(rayan.getByText(/en attente de la revue d’un responsable ou du chef de projet/)).toBeVisible();

    await lina.goto("/fr/notifications");
    await lina.getByRole("link").filter({ hasText: title }).click();
    await expect(lina.getByRole("heading", { name: "Revue", exact: true })).toBeVisible();
    await expect(lina.getByLabel(/Note de qualité/)).toHaveCount(0);
    await lina.getByRole("button", { name: "Valider", exact: true }).last().click();
    await lina.getByRole("alertdialog").getByRole("button", { name: "Valider", exact: true }).click();
    await expect(lina.getByText("Validé", { exact: true }).first()).toBeVisible();
    await expect(lina.getByRole("heading", { name: "Revue", exact: true })).toHaveCount(0);
  });
});
