import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";
import { askForCode, typeCode } from "./support/login";
import { waitForEmail } from "./support/mailbox";

// Adding a member or a project changes what other scenarios count (the directory, the org chart, the projects):
// this file runs after them (the files run one at a time, in alphabetical order). Decisions D-024, D-025.

const EMAIL = "recrue.e2e@example.invalid";

test("Samia, head of Operations, adds a member, who is e-mailed and signs in with a code", async ({ browser }) => {
  const samia = await (await browser.newContext({ storageState: sessionFile("samia") })).newPage();
  await samia.goto("/fr/directory");
  await samia.getByRole("link", { name: "Ajouter un membre" }).click();
  // The directory left behind stays in the page, hidden, with its own "Unité" filter: the form's fields.
  const form = samia.getByRole("form", { name: "Ajouter un membre" });
  await form.getByLabel("Prénom").fill("Recrue");
  await form.getByLabel("Nom", { exact: true }).fill("E2E");
  await form.getByLabel("Adresse e-mail (Gmail ou de l'école)").fill(EMAIL);
  await form.getByLabel("Unité").selectOption({ label: "Operations & Partnerships Department" });
  // A head gives no leadership role: only the department's regular ones.
  const roles = form.getByLabel("Rôle");
  await expect(roles.getByRole("option", { name: "Operations Lead" })).toHaveCount(0);
  await roles.selectOption({ label: "Logistics Coordinator" });
  const since = Date.now();
  await form.getByRole("button", { name: "Ajouter le membre" }).click();
  await expect(samia.getByText(`Recrue E2E fait maintenant partie de l'ERP : un e-mail à ${EMAIL}`)).toBeVisible();

  // The welcome e-mail says how to sign in.
  const welcome = await waitForEmail(EMAIL, since, "/fr/login");
  expect(welcome).toContain("Samia Demo");

  // The new member signs in with the code e-mailed to this address.
  const recruit = await (await browser.newContext()).newPage();
  await recruit.goto("/fr/login");
  const message = await askForCode(recruit, EMAIL);
  await typeCode(recruit, message.code);
  await expect(recruit.getByRole("heading", { name: "Bonjour Recrue" })).toBeVisible();
});

// The Team Manager adds people inside their own team only, and creates the Parts of its Programs
// (backend/apps/members/authorization.py): the club's departments and the other teams are for the club administrators.
test("Omar, the Team Manager, gives Yacine a second department, then creates a Part of the EV he leads", async ({
  browser,
}) => {
  const omar = await (await browser.newContext({ storageState: sessionFile("omar") })).newPage();
  await omar.goto("/fr/directory");
  await omar.getByRole("link", { name: "Ouvrir la fiche complète de Yacine Demo" }).first().click();
  await omar.getByRole("link", { name: "Modifier" }).click();
  await expect(omar.getByRole("heading", { level: 1, name: "Modifier Yacine Demo" })).toBeVisible();

  const assign = omar.getByRole("form", { name: "Ajouter une affectation" });
  const units = assign.getByLabel("Unité");
  await expect(units.getByRole("option", { name: "Formula Student Team" })).toHaveCount(1);
  await expect(units.getByRole("option", { name: "Project Department" })).toHaveCount(0);
  await expect(units.getByRole("option", { name: "MATE ROV Team" })).toHaveCount(0);
  await units.selectOption({ label: "Chassis & Ergonomics" });
  await assign.getByLabel("Rôle").selectOption({ label: "Chassis & Ergonomics Engineer" });
  await assign.getByRole("button", { name: "Ajouter l'affectation" }).click();
  const memberships = omar.getByRole("list", { name: "Affectations et postes" });
  await expect(memberships.getByText("Chassis & Ergonomics Engineer", { exact: true })).toBeVisible();

  // The new project, step by step: a Part takes the unit and the season of its Program.
  const name = "Banc moteur E2E";
  await omar.goto("/fr/projects");
  await omar.getByRole("link", { name: "Nouveau projet" }).click();
  await expect(omar.getByRole("button", { name: "Nouveau projet club" })).toHaveCount(0);
  await omar.getByRole("button", { name: "Nouveau projet technique" }).click();
  const step = (title: string) => omar.getByRole("heading", { level: 2, name: title, exact: true });
  const next = omar.getByRole("button", { name: "Enregistrer et continuer" });
  await expect(step("Informations")).toBeVisible();
  await omar.getByLabel("Nom du projet").fill(name);
  await omar.getByLabel("Programme technique parent").selectOption({ label: "[DEMO] EV 2027 (Formula Student Team)" });
  for (const title of ["Structure", "Départements", "Sous-systèmes", "Rôles", "Membres & Affectations"]) {
    await next.click();
    await expect(step(title)).toBeVisible();
  }
  await omar.getByLabel(/^Chef de projet/).selectOption({ label: "Yacine Demo" });
  await next.click();
  await expect(omar.getByText("Tout est prêt, vous pouvez créer le projet.")).toBeVisible();
  await omar.getByRole("button", { name: "Créer et lancer le projet" }).click();
  await expect(omar.getByText(`Le projet « ${name} » a été créé avec succès.`)).toBeVisible();
  await omar.getByRole("link", { name: "Ouvrir le projet" }).click();
  await expect(omar.getByRole("heading", { level: 1, name })).toBeVisible();
  await expect(omar.getByText("Chef de projet : Yacine Demo")).toBeVisible();
  await expect(omar.getByText(/\[DEMO\] EV 2027/).first()).toBeVisible();
});
