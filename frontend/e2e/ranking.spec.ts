import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

const HELP = "Réglage de la géométrie avec l'équipe (E2E)";

// Option B (backend/apps/ranking/access.py): the monthly ranking exists only for the Ranking Admins, the Team Leads and
// the Team Managers, here Omar (e2e_reset). The publication is tested by the backend (apps/ranking/tests.py).
// The fields are found by their role: the page left behind stays in the document, hidden.
test("the Team Manager gives Yacine points and assesses his month; the members never see the ranking", async ({
  browser,
}) => {
  const omar = await (await browser.newContext({ storageState: sessionFile("omar") })).newPage();

  // Omar decides for his team: the points he gives are validated at once.
  await omar.goto("/fr/ranking/contributions");
  await omar.getByRole("combobox", { name: "Pour qui", exact: true }).selectOption({ label: "Yacine Demo" });
  await omar.getByRole("combobox", { name: "Points", exact: true }).selectOption("2");
  await omar.getByRole("textbox", { name: "Ce qui a été fait", exact: true }).fill(HELP);
  await omar.getByRole("button", { name: "Proposer" }).click();
  await expect(
    omar.getByRole("listitem").filter({ hasText: HELP }).getByText("Validés", { exact: true }),
  ).toBeVisible();

  // Then he assesses Yacine's month.
  await omar.getByRole("link", { name: "Équipe", exact: true }).click();
  await omar.getByRole("link", { name: "Yacine Demo", exact: true }).click();
  await expect(omar.getByRole("heading", { level: 1, name: "Yacine Demo" })).toBeVisible();
  await omar
    .getByRole("combobox", { name: "Communication de l'avancement et des blocages", exact: true })
    .selectOption("4");
  await omar.getByRole("combobox", { name: "Engagement dans les événements", exact: true }).selectOption("na");
  await omar.getByRole("textbox", { name: "Pourquoi N/A (Événements)", exact: true }).fill("Aucun événement");
  await omar.getByRole("button", { name: "Enregistrer l'évaluation" }).click();
  await expect(omar.getByText("Évaluation enregistrée.")).toBeVisible();
  await expect(omar.getByText("Événements : N/A (Aucun événement)")).toBeVisible();

  // Neither the person assessed nor the others know about it: no link, and the pages do not exist for them.
  for (const person of ["yacine", "rayan"] as const) {
    const page = await (await browser.newContext({ storageState: sessionFile(person) })).newPage();
    await page.goto("/fr");
    await expect(page.getByRole("link", { name: "Projets", exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: /Classement/ })).toHaveCount(0);
    for (const address of ["/fr/ranking", "/fr/ranking/contributions"]) {
      await page.goto(address);
      await expect(page.getByText("Élément introuvable : il a peut-être été supprimé.")).toBeVisible();
      await expect(page.getByText(HELP)).toHaveCount(0);
    }
  }
});
