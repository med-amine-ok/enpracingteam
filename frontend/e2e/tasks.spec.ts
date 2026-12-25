import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

// The Tasks pages have left the menu (stage 5 of their replacement by the work orders): the tasks already there are
// still finished here, until the pages are deleted. The steps of a task are tested in backend/apps/tasks/tests.py.

test.describe("as Lina, manager of the EV project", () => {
  test.use({ storageState: sessionFile("lina") });

  test("finds work orders where the tasks were, and no way to create a task", async ({ page }) => {
    await page.goto("/fr");
    await expect(page.getByRole("link", { name: "Ordres de travail", exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: /^(Tâches|Mes tâches)/ })).toHaveCount(0);

    await page.goto("/fr/projects");
    await page.getByRole("link", { name: /\[DEMO\] EV 2027/ }).click();
    await expect(page.getByRole("tab", { name: "Ordres de travail" })).toHaveAttribute("aria-selected", "true");
    await page.getByRole("link", { name: "Petit travail" }).click();
    await expect(page).toHaveURL(/\/fr\/work\/orders\/small-job\?project=\d+$/);
    await expect(page.getByLabel("Titre")).toBeVisible();

    await page.goto("/fr/tasks/new?project=1"); // a link kept from before
    await expect(page).toHaveURL(/\/fr\/work\/orders\/small-job$/);
  });
});

test.describe("as Rayan, assigned to a task he may not edit", () => {
  test.use({ storageState: sessionFile("rayan") });

  test("follows it as a work order: its reference, its phase and its next step", async ({ page }) => {
    await page.goto("/fr/tasks");
    await page.getByRole("link", { name: "Modéliser le pack batterie en CAO" }).click();
    // The task's own reference ("Référence" is read by screen readers), not one of the board left behind, hidden.
    await expect(page.getByText(/^Référence DEV27-\d{3}$/)).toBeVisible();
    const card = page.locator("section").filter({ has: page.getByRole("heading", { name: "Avancement" }) });
    await card.getByLabel("Phase en cours").fill("Modules (E2E)");
    await card.getByLabel("Prochaine étape").fill("Revue du boîtier (E2E)");
    await card.getByRole("button", { name: "Enregistrer l'avancement" }).click();
    await expect(card.getByText("Avancement enregistré.")).toBeVisible();
    await page.reload(); // saved by the API
    await expect(card.getByText("Revue du boîtier (E2E)").first()).toBeVisible();
  });

  test("sees the whole team's tasks, by team or as a list", async ({ page }) => {
    await page.goto("/fr/tasks");
    await page.getByRole("button", { name: "Toutes les tâches" }).click();
    await page.getByRole("button", { name: "Équipes", exact: true }).click();
    await expect(page.getByRole("heading", { level: 3, name: "Electronics" })).toBeVisible();
    await page.getByRole("button", { name: "Liste", exact: true }).click();
    await page.getByRole("table").getByRole("link", { name: "Modéliser le pack batterie en CAO" }).click();
    await expect(page.getByText(/^Référence DEV27-\d{3}$/)).toBeVisible();
  });

  test("prints the team's report alone: no menu, no top bar, no controls", async ({ page }) => {
    await page.goto("/fr/tasks");
    await page.getByRole("button", { name: "Toutes les tâches" }).click();
    await page.getByRole("button", { name: "Rapport", exact: true }).click();
    const table = page.getByRole("table");
    await expect(table.getByRole("link", { name: "Modéliser le pack batterie en CAO" })).toBeVisible();

    await page.emulateMedia({ media: "print" });
    await expect(table.getByRole("link", { name: "Modéliser le pack batterie en CAO" })).toBeVisible();
    await expect(page.getByRole("banner")).toBeHidden();
    await expect(page.getByRole("link", { name: "Réunions" })).toBeHidden(); // the menu
    await expect(page.getByRole("button", { name: "Imprimer" })).toBeHidden();
    await expect(page.getByRole("button", { name: "Rapport", exact: true })).toBeHidden();
    // The page takes the whole width of the sheet, not the menu's column.
    const width = await page.getByRole("main").evaluate((main) => main.getBoundingClientRect().width);
    expect(width).toBeGreaterThan(page.viewportSize()!.width * 0.9);
  });

  test("moves it forward through its steps only, and comments on it", async ({ page }) => {
    await page.goto("/fr/tasks");
    await page.getByRole("link", { name: "Modéliser le pack batterie en CAO" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Modéliser le pack batterie en CAO" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Soumettre", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Déclarer un blocage" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Modifier" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Supprimer" })).toHaveCount(0); // Lina's comment is hers

    await page.getByLabel("Ajouter un commentaire").fill("Les cellules arrivent lundi (E2E).");
    await page.getByRole("button", { name: "Publier" }).click();
    await expect(page.getByText("Les cellules arrivent lundi (E2E).")).toBeVisible();

    await page.getByRole("button", { name: "Supprimer" }).click();
    await page.getByRole("button", { name: "Confirmer la suppression" }).click();
    await expect(page.getByText("Les cellules arrivent lundi (E2E).")).toHaveCount(0);
  });

  test("my tasks: his own across projects, or the whole team's", async ({ page }) => {
    await page.goto("/fr/tasks");
    await expect(page.getByRole("button", { name: "Mes tâches" })).toHaveAttribute("aria-pressed", "true");
    await expect(
      page.getByRole("region", { name: "En cours" }).getByRole("link", { name: "Modéliser le pack batterie en CAO" }),
    ).toBeVisible();
    await expect(page.getByRole("link", { name: "Réserver l'amphithéâtre" })).toHaveCount(0);

    await page.getByRole("button", { name: "Toutes les tâches" }).click();
    await expect(page.getByRole("link", { name: "Réserver l'amphithéâtre" })).toBeVisible();
  });

  test("is right to left in Arabic", async ({ page }) => {
    await page.goto("/ar/tasks");
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    await expect(page.getByRole("heading", { level: 1, name: "المهام" })).toBeVisible();
    await expect(page.getByRole("button", { name: "مهامي" })).toHaveAttribute("aria-pressed", "true");
    await expect(
      page
        .getByRole("region", { name: "قيد الإنجاز" })
        .getByRole("link", { name: "Modéliser le pack batterie en CAO" }),
    ).toBeVisible();
  });
});
