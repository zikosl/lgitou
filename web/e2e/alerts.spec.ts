// Arrival alerts and product events, with SYNTHETIC API answers.

import { expect, test, type Page } from "@playwright/test";

const SCREENS = "test-results/screens";
const USER = { email: "seller@example.test", created_at: "2026-12-01T09:00:00+01:00" };

type State = { telegram: "none" | "pending" | "active"; items: { id: number; query: string }[]; max: number };

async function serve(page: Page, state: State) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ json: { accounts: true, user: null } }),
  );
  await page.route("**/api/search/alerts**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    calls.push({ method: request.method(), path, body: request.postDataJSON() });
    if (request.method() === "POST") {
      state.items.push({ id: state.items.length + 1, query: request.postDataJSON().query });
      return route.fulfill({ status: 201, json: { id: state.items.length } });
    }
    if (request.method() === "DELETE") {
      state.items = state.items.filter((item) => !path.endsWith(`/${item.id}`));
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({ json: state });
  });
  await page.route("**/api/search/telegram/link", async (route) => {
    const request = route.request();
    const body = request.method() === "POST" ? request.postDataJSON() : null;
    calls.push({ method: request.method(), path: "/api/search/telegram/link", body });
    if (request.method() === "DELETE") {
      state.telegram = "none";
      return route.fulfill({ status: 204 });
    }
    state.telegram = "pending";
    return route.fulfill({ status: 201, json: { url: "https://t.me/demo_bot?start=abc" } });
  });
  return calls;
}

test("no Telegram link before the consent box; unlink undoes it", async ({ page }) => {
  const calls = await serve(page, { telegram: "none", items: [], max: 3 });
  await page.goto("/ar/alerts");

  const connect = page.getByRole("button", { name: "اربط Telegram" });
  await expect(connect).toBeDisabled();
  expect(calls.filter((call) => call.path.endsWith("/telegram/link"))).toEqual([]);

  await page.getByRole("checkbox").check();
  await connect.click();
  await expect(page.getByRole("link", { name: "حل Telegram وكمل الربط" })).toHaveAttribute(
    "href",
    "https://t.me/demo_bot?start=abc",
  );
  expect(calls.find((call) => call.method === "POST" && call.path.endsWith("/link"))?.body).toEqual({
    consent: true,
  });

  await page.getByRole("button", { name: "فك الربط" }).click();
  await expect(page.getByRole("checkbox")).not.toBeChecked();
});

test("an alert is added and removed, and the cap closes the form", async ({ page }) => {
  await serve(page, { telegram: "active", items: [], max: 1 });
  await page.goto("/fr/alerts");
  await page.getByLabel("Produit à surveiller").fill("chargeur");
  await page.getByRole("button", { name: "Ajouter l'alerte" }).click();
  await expect(page.getByText("chargeur")).toBeVisible();
  await expect(page.getByText("1 sur 1")).toBeVisible();
  await expect(page.getByRole("button", { name: "Ajouter l'alerte" })).toBeDisabled();
  await page.screenshot({ path: `${SCREENS}/alerts-fr.png`, fullPage: true });
  await page.getByRole("button", { name: "Supprimer" }).click();
  await expect(page.getByText("Tu n'as créé aucune alerte.")).toBeVisible();
});

test("events carry fixed words only", async ({ page }) => {
  const sent: { name: string; props: Record<string, unknown> }[] = [];
  await page.route("**/api/events", (route) => {
    sent.push(route.request().postDataJSON());
    return route.fulfill({ status: 204 });
  });
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ json: { accounts: true, user: null } }),
  );
  await page.route("**/api/search/text**", (route) =>
    route.fulfill({
      json: { best_tier: null, category: null, only_old: false, offers_count: 0, groups: [], counted: false },
    }),
  );
  await page.goto("/fr");
  await page.getByLabel("Ou écris le nom du produit").fill("secret-0550123456");
  await page.getByRole("button", { name: "Chercher" }).click();
  await expect.poll(() => sent.map((event) => event.name)).toContain("search_zero_result_seen");
  expect(JSON.stringify(sent)).not.toContain("0550123456");
});
