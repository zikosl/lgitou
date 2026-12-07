// The price page, with SYNTHETIC API answers.

import { expect, test, type Page } from "@playwright/test";

const SCREENS = "test-results/screens";
const USER = { email: "seller@example.test", created_at: "2026-12-01T09:00:00+01:00" };

const base = {
  accounts: 1, photo_week: 20, photo_month: 50, name_week: 40, name_month: 100,
  offers_per_search: null, comparison: true, similar_products: false,
  arrived_today_limit: null, arrived_today_filters: false, alerts_max: 3,
  saved_max: 50, devices_max: 1, trial_days: 0, locked: false,
};

const list = (current: string | null) => ({
  plans: [
    { ...base, code: "free", offers_per_search: 3, comparison: false, trial_days: 7, arrived_today_limit: 10, alerts_max: 1, saved_max: 10, prices: {} },
    { ...base, code: "debutant", photo_week: 150, photo_month: 400, name_week: 500, name_month: 1200, prices: { "30": 990, "90": 2590 } },
    { ...base, code: "pro", photo_week: 700, photo_month: 2000, name_week: 2000, name_month: 5000, arrived_today_filters: true, alerts_max: 20, saved_max: 500, similar_products: true, devices_max: 2, prices: { "30": 1490, "90": 3890 } },
    { ...base, code: "business", photo_week: 1400, photo_month: 4000, name_week: 4000, name_month: 10000, arrived_today_filters: true, alerts_max: 100, saved_max: 500, similar_products: true, accounts: 3, devices_max: 2, prices: { "30": 3900, "90": 9990 } },
  ],
  founding: { open: true, taken: 4, limit: 300, until: "2027-03-31" },
  current,
  preselected: 30,
  whatsapp: "213555000111",
});

async function serve(page: Page, signedIn: boolean) {
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({
      json: signedIn
        ? { accounts: true, user: USER, plan: { code: "free", ends_at: null, trial_until: null,
            photo: { week_left: 1, week_limit: 20, month_left: 1, month_limit: 50, week_resets_at: USER.created_at, month_resets_at: USER.created_at },
            name: { week_left: 1, week_limit: 40, month_left: 1, month_limit: 100, week_resets_at: USER.created_at, month_resets_at: USER.created_at } } }
        : { accounts: true, user: null },
    }),
  );
  await page.route("**/api/auth/plans", (route) =>
    route.fulfill({ json: list(signedIn ? "free" : null) }),
  );
}

test("a visitor sees every price and is asked to sign in before paying", async ({ page }) => {
  await serve(page, false);
  await page.goto("/ar/pricing");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("الأسعار");
  await expect(page.getByText("اللي ننصحو بيها")).toBeVisible();
  await expect(page.getByText(/خلّصو لحد الآن: 4/)).toBeVisible();
  await expect(page.getByRole("link", { name: "ابدا بلاش" })).toBeVisible();
  // The refund rule is said once, before any choice.
  await expect(page.getByText(/ما كاينش ضمان إسترجاع/)).toHaveCount(1);
  await expect(page.getByRole("heading", { name: "الخلاص والاسترجاع" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "الحدود والمدة" })).toBeVisible();
  // The account of the build is shown; the empty one leaves no trace.
  await expect(page.getByText("TEST-CCP-000")).toBeVisible();
  await expect(page.getByText("رقم RIP")).toHaveCount(0);
  await expect(page.getByText(/ما محلولش/)).toHaveCount(0);
  // Nothing is chosen for the seller.
  await expect(page.getByRole("link", { name: /واتساب/ })).toHaveCount(0);
  await page.getByRole("button", { name: "اختار Pro" }).click();
  await expect(page.getByRole("link", { name: "ادخل للحساب باش تكمل" })).toBeVisible();
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(extra).toBeLessThanOrEqual(0);
  await page.screenshot({ path: `${SCREENS}/pricing-ar.png`, fullPage: true });
});

test("the message carries the chosen plan, duration and price, after the terms", async ({
  page,
}) => {
  await serve(page, true);
  await page.goto("/fr/pricing?plan=pro&days=90");
  await expect(page.getByRole("button", { name: "Pro choisi" })).toBeVisible();
  await expect(page.getByLabel("90 jours")).toBeChecked();
  await expect(page.getByRole("button", { name: /WhatsApp/ })).toBeDisabled();
  await page.getByLabel(/J'ai lu/).check();
  await expect(page.getByText(/5 à 45 minutes/)).toBeVisible();
  // The footer says who runs the site, with the same number and no ready message.
  await expect(page.locator("footer .owner")).toContainText("Test Payee");
  await expect(page.locator("footer .owner a")).toHaveAttribute("href", "https://wa.me/213555000111");
  const link = page.getByRole("main").getByRole("link", { name: /WhatsApp/ });
  const message = decodeURIComponent((await link.getAttribute("href"))!);
  expect(message).toContain("Pro");
  expect(message).toContain("90");
  expect(message.replace(/\s/g, "")).toContain("3890");
  expect(message).toContain(USER.email);

  // Another plan: the terms are asked again.
  await page.getByRole("button", { name: "Choisir Débutant" }).click();
  await expect(page.getByRole("button", { name: /WhatsApp/ })).toBeDisabled();
  await expect(page.getByText(/Pas de garantie de remboursement/)).toHaveCount(1);
});

test("without a WhatsApp number no account number is shown", async ({ page }) => {
  await serve(page, false);
  await page.route("**/api/auth/plans", (route) =>
    route.fulfill({ json: { ...list(null), whatsapp: null } }),
  );
  await page.goto("/en/pricing");
  await expect(page.getByText(/The WhatsApp button is not available/)).toBeVisible();
  await expect(page.getByText("TEST-CCP-000")).toHaveCount(0);
});

for (const [lang, width] of [["ar", 390], ["fr", 390], ["ar", 1280], ["en", 1280]] as const) {
  test(`the cards fit: ${lang} at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await serve(page, true);
    await page.goto(`/${lang}/pricing?plan=pro`);
    await expect(page.locator(".plan-card")).toHaveCount(4);
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(extra).toBeLessThanOrEqual(0);
    await page.screenshot({
      path: `${SCREENS}/pricing-${lang}-${width}.png`,
      fullPage: true,
      animations: "disabled",
    });
  });
}
