// Login and account screens on a phone, with SYNTHETIC API answers.

import { fileURLToPath } from "node:url";

import { expect, test, type Page } from "@playwright/test";

const PHOTO = fileURLToPath(new URL("../public/icon-512.png", import.meta.url));
const SCREENS = "test-results/screens";
const EMAIL = "seller@example.test";
const USER = { email: EMAIL, created_at: "2026-12-01T09:00:00+01:00" };

const EMPTY = {
  best_tier: 5, category: null, only_old: false, offers_count: 0, groups: [],
};

// The accounts part of the API: one right code, a session kept here.
async function api(page: Page, state = { signedIn: false }) {
  const sent: { path: string; body: unknown }[] = [];
  await page.route("**/api/auth/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace("/api/auth/", "");
    const body = request.postData() ? request.postDataJSON() : null;
    sent.push({ path, body });
    if (path === "me") {
      return route.fulfill({
        json: { accounts: true, user: state.signedIn ? USER : null },
      });
    }
    if (path === "otp/request") {
      return route.fulfill({ status: 202, json: { sent: true } });
    }
    if (path === "otp/verify") {
      if (body.code !== "123456") {
        return route.fulfill({ status: 400, json: { detail: { code: "bad_code" } } });
      }
      state.signedIn = true;
      return route.fulfill({ json: { user: USER, new_account: true } });
    }
    state.signedIn = false;
    return route.fulfill({ status: 204 });
  });
  await page.route("**/api/search/**", (route) =>
    state.signedIn
      ? route.fulfill({ json: EMPTY })
      : route.fulfill({ status: 401, json: { detail: { code: "auth_required" } } }),
  );
  return { sent, state };
}

async function noSideScroll(page: Page) {
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(extra).toBeLessThanOrEqual(0);
}

test("a search asks to sign in, then goes on by itself", async ({ page }) => {
  const { sent } = await api(page);
  await page.goto("/ar");
  await page.locator('input[type="file"]').setInputFiles(PHOTO);
  await page.getByRole("button", { name: "قلّب على هذا" }).click();

  await expect(page.getByRole("heading", { name: "ادخل باش نكمّلو البحث" })).toBeVisible();
  const send = page.getByRole("button", { name: "ابعثلي الكود" });
  await expect(send).toBeDisabled();
  await page.getByLabel("الإيمايل تاعك").fill(`  ${EMAIL} `);
  await noSideScroll(page);
  await page.screenshot({ path: `${SCREENS}/login-email-ar.png`, fullPage: true });
  await send.click();

  const code = page.getByLabel("الكود (6 أرقام)");
  await expect(page.getByText(EMAIL)).toBeVisible();
  await code.fill("000 000");
  await page.getByRole("button", { name: "ادخل", exact: true }).click();
  await expect(page.locator('.login [role="alert"]')).toContainText("الكود غالط");
  await code.fill("123456");
  await page.screenshot({ path: `${SCREENS}/login-code-ar.png`, fullPage: true });
  await page.getByRole("button", { name: "ادخل", exact: true }).click();

  // The photo was kept: its results appear without choosing it again.
  await expect(page.getByRole("heading", { name: "ما لقيناهوش اليوم." })).toBeVisible();
  expect(sent.filter((r) => r.path === "otp/request").map((r) => r.body)).toEqual([
    { email: EMAIL },
  ]);
  // The counters ask "me" again after a search: only the sign-in calls count here.
  expect(sent.filter((r) => r.path === "otp/verify").at(-1)!.body).toEqual({
    email: EMAIL,
    code: "123456",
  });
});

test("the account page signs in, out and deletes after a confirmation", async ({ page }) => {
  const { sent } = await api(page);
  await page.goto("/ar");
  await page.getByRole("link", { name: "حسابي" }).click();
  await expect(page).toHaveURL(/\/ar\/account$/);

  async function signIn() {
    await page.getByLabel("الإيمايل تاعك").fill(EMAIL);
    await page.getByRole("button", { name: "ابعثلي الكود" }).click();
    await page.getByLabel("الكود (6 أرقام)").fill("123456");
    await page.getByRole("button", { name: "ادخل", exact: true }).click();
    await expect(page.getByText("داخل بـ")).toBeVisible();
  }

  await signIn();
  await page.getByRole("button", { name: "اخرج من الحساب" }).click();
  await expect(page.getByLabel("الإيمايل تاعك")).toBeVisible();

  await signIn();
  await page.getByRole("button", { name: "امسح الحساب تاعي" }).click();
  await expect(page.getByText("ما نقدروش نرجعوهم")).toBeVisible();
  expect(sent.some((r) => r.path === "account/delete")).toBe(false);
  await noSideScroll(page);
  await page.screenshot({ path: `${SCREENS}/account-delete-ar.png`, fullPage: true });
  await page.getByRole("button", { name: "إيه، امسحو" }).click();

  await expect(page.getByLabel("الإيمايل تاعك")).toBeVisible();
  expect(sent.find((r) => r.path === "account/delete")!.body).toEqual({
    confirm: "delete",
  });
});

test("a refused device says from when to try again", async ({ page }) => {
  await api(page);
  await page.route("**/api/auth/otp/verify", (route) =>
    route.fulfill({
      status: 403,
      json: {
        detail: { code: "device_limit", available_at: "2026-12-08T13:30:00+00:00" },
      },
    }),
  );
  await page.goto("/ar/account");
  await page.getByLabel("الإيمايل تاعك").fill(EMAIL);
  await page.getByRole("button", { name: "ابعثلي الكود" }).click();
  await page.getByLabel("الكود (6 أرقام)").fill("123456");
  await page.getByRole("button", { name: "ادخل", exact: true }).click();

  const refused = page.locator('.login [role="alert"]');
  await expect(refused).toContainText("محلول في جهاز آخر");
  await expect(refused).toContainText("8 ديسمبر 14:30");
});

test("a copy without accounts says so", async ({ page }) => {
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ json: { accounts: false, user: null } }),
  );
  await page.goto("/fr/account");

  await expect(page.getByText("Les comptes sont désactivés")).toBeVisible();
  await expect(page.getByLabel("Ton e-mail")).toHaveCount(0);
});
