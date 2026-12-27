import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

// Leila presides over the club (e2e_reset). Nothing is saved here: the roles are the whole team's rights.
test.describe("Roles and permission groups (/admin/roles)", () => {
  test("the President finds a role, opens it and leaves without changing it", async ({ browser }) => {
    const leila = await (await browser.newContext({ storageState: sessionFile("leila") })).newPage();
    const writes: string[] = [];
    leila.on("request", (request) => {
      if (/\/api\/.*roles/.test(request.url()) && !["GET", "OPTIONS"].includes(request.method())) {
        writes.push(`${request.method()} ${request.url()}`);
      }
    });

    await leila.goto("/fr/admin/roles");
    await expect(leila.getByRole("heading", { level: 1, name: "Rôles et groupes de permissions" })).toBeVisible();
    await expect(leila.getByText("board-member", { exact: true })).toBeVisible();
    await expect(leila.getByText("team-manager", { exact: true })).toBeVisible();

    // By scope, then by name.
    await leila.getByLabel("Périmètre", { exact: true }).selectOption("technical");
    await expect(leila.getByText("board-member", { exact: true })).toHaveCount(0);
    await leila.getByLabel("Rechercher", { exact: true }).fill("team-manager");
    await expect(leila.getByRole("button", { name: /^Modifier/ })).toHaveCount(1);
    // A role of the system cannot be deleted.
    await expect(leila.getByRole("button", { name: /^Supprimer/ })).toHaveCount(0);

    await leila.getByRole("button", { name: /^Modifier/ }).click();
    await expect(leila.getByRole("heading", { name: "Modifier le rôle" })).toBeVisible();
    const name = leila.getByLabel("Nom du rôle");
    await expect(name).toHaveValue("Team Manager");
    await name.fill("Team Manager (E2E)");
    await leila.getByRole("button", { name: "Annuler", exact: true }).click();
    await expect(leila.getByLabel("Nom du rôle")).toHaveCount(0);
    await expect(leila.getByText("Team Manager", { exact: true })).toBeVisible();
    expect(writes).toEqual([]);
  });

  test("is closed to an ordinary member", async ({ browser }) => {
    const rayan = await (await browser.newContext({ storageState: sessionFile("rayan") })).newPage();
    await rayan.goto("/fr/admin/roles");
    await expect(rayan.getByText(/Seuls les administrateurs système du club peuvent gérer les rôles/)).toBeVisible();
    await expect(rayan.getByRole("button", { name: /^Modifier/ })).toHaveCount(0);
    await expect(rayan.getByRole("link", { name: "Rôles et accès" })).toHaveCount(0);
  });
});
