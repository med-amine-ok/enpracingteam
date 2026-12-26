import { expect, test } from "@playwright/test";
import { sessionFile } from "./support/env";

// seed_demo gives Lina an unread notification (a purchase to approve) and Mehdi another one (a purchase to order).
// Lina's panel may also hold the alert she read in finance.spec.ts.
// The work's own notifications, in the ERP and by e-mail, are tested in work.spec.ts.

test.describe("as Lina", () => {
  test.use({ storageState: sessionFile("lina") });

  test("the bell says what is unread; opening one leads to it and marks it read", async ({ page }) => {
    await page.goto("/fr");
    await page.getByRole("button", { name: "Notifications : 1 non lue", exact: true }).click();
    const panel = page.getByRole("region", { name: "Notifications" });
    await panel.getByRole("link", { name: /Demande d'achat à valider : .+ « Support moteur »/ }).click();

    await expect(page.getByRole("heading", { level: 1, name: /Support moteur/ })).toBeVisible();
    await expect(page.getByRole("button", { name: "Notifications", exact: true })).toBeVisible(); // no unread left
  });
});

test.describe("as Mehdi", () => {
  test.use({ storageState: sessionFile("mehdi") });

  test("lists them in Arabic too, then marks them all read", async ({ page }) => {
    await page.goto("/ar/notifications");
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    await expect(page.getByRole("heading", { level: 1, name: "الإشعارات" })).toBeVisible();
    await expect(page.getByRole("listitem").filter({ hasText: "Rotules de direction M10" })).toBeVisible();

    await page.getByRole("button", { name: "تعليم الكل كمقروء" }).click();
    await expect(page.getByRole("button", { name: "الإشعارات", exact: true })).toBeVisible(); // no unread left
  });
});
