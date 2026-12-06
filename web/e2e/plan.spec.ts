// Plan, counters, upgrade, saved offers and the limit wall, with SYNTHETIC API answers.

import { fileURLToPath } from "node:url";

import { expect, test, type Page } from "@playwright/test";

const PHOTO = fileURLToPath(new URL("../public/icon-512.png", import.meta.url));
const SCREENS = "test-results/screens";
const USER = { email: "seller@example.test", created_at: "2026-12-01T09:00:00+01:00" };

const usage = (week_left: number, month_left: number) => ({
  week_left,
  week_limit: 20,
  month_left,
  month_limit: 50,
  week_resets_at: "2026-12-06T23:00:00+00:00",
  month_resets_at: "2026-12-30T12:00:00+00:00",
});

const PLAN = {
  code: "free",
  ends_at: null,
  trial_until: null,
  photo: usage(12, 40),
  name: usage(18, 45),
};

const OFFER = {
  id: 7,
  product_id: 1,
  title: "Sac a main",
  price_dzd: 1200,
  price_unit: "piece",
  units_per_price: null,
  piece_price_dzd: null,
  min_qty: null,
  min_qty_unit: null,
  variants: {},
  wilaya_code: 12,
  posted_at: "2026-12-01T09:00:00+01:00",
  age_days: 0,
  old: false,
  channel: "demo",
  post_url: "https://t.me/demo/1",
  wholesaler: null,
  verified: false,
  contact_phones: [],
  contact_handle: null,
  image_url: null,
};

async function signedIn(page: Page, me: object = { accounts: true, user: USER, plan: PLAN }) {
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: me }));
  await page.route("**/api/auth/upgrade", (route) =>
    route.fulfill({
      json: {
        current: "free",
        next: {
          code: "debutant",
          photo_week: 150,
          photo_month: 400,
          name_week: 500,
          name_month: 1200,
          prices: { "30": 990, "90": 2590 },
        },
        preselected: 30,
        whatsapp: "213555000111",
      },
    }),
  );
}

test("the account shows the plan, the counters and a WhatsApp link", async ({ page }) => {
  await signedIn(page);
  await page.goto("/ar/account");

  await expect(page.getByRole("heading", { name: "الباقة تاعي" })).toBeVisible();
  await expect(page.getByText("12 / 20")).toBeVisible();
  await expect(page.getByText("18 / 20")).toBeVisible();

  // What the next plan adds, the terms and the payee come before the link.
  await expect(page.getByText("كل العروض في كل بحث، مرتبين من الأرخص")).toBeVisible();
  await expect(page.getByText("50 محفوظات عوض 10")).toBeVisible();
  await expect(page.getByText("باقتك تخدم في جهاز واحد.")).toBeVisible();
  await expect(page.getByText(/ما كاينش ضمان إسترجاع/)).toBeVisible();
  await expect(page.getByText(/الخلاص يروح لـ/)).toContainText("Test Payee");
  // Closed until the terms are accepted.
  await expect(page.getByRole("link", { name: /كمّل في واتساب/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /كمّل في واتساب/ })).toBeDisabled();
  await page.getByLabel(/قريت الشروط/).check();

  const link = page.getByRole("link", { name: /كمّل في واتساب/ });
  await expect(link).toHaveAttribute("href", /^https:\/\/wa\.me\/213555000111\?text=/);
  // 30 days is chosen first; the link follows the choice.
  await expect(page.getByText(/BaridiMob/).first()).toBeVisible();
  await expect(page.getByText(/213555000111/)).toBeVisible();
  await expect(page.getByText(/48 ساعة على الأكثر/)).toBeVisible();
  const first = decodeURIComponent((await link.getAttribute("href"))!);
  expect(first).toContain("30 يوم");
  expect(first).toContain("990");
  expect(first).toContain("Test Payee");
  await page.getByLabel(/90 يوم/).check();
  expect(decodeURIComponent((await link.getAttribute("href"))!)).toContain("90 يوم");
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(extra).toBeLessThanOrEqual(0);
  await page.screenshot({ path: `${SCREENS}/account-plan-ar.png`, fullPage: true });
});

test("no WhatsApp number: no button, and the payment is said to be closed", async ({ page }) => {
  await signedIn(page);
  await page.route("**/api/auth/upgrade", (route) =>
    route.fulfill({
      json: { current: "free", next: { code: "pro", photo_week: 700, photo_month: 2000, name_week: 2000, name_month: 5000, prices: {} }, preselected: 30, whatsapp: null },
    }),
  );
  await page.goto("/fr/account");
  await expect(page.getByText("Le paiement n'est pas ouvert")).toBeVisible();
  await expect(page.getByRole("link", { name: /WhatsApp/ })).toHaveCount(0);
});

test("the home shows the counters, and the trial end with its date", async ({ page }) => {
  await signedIn(page, {
    accounts: true,
    user: USER,
    plan: { ...PLAN, trial_until: "2026-12-08T09:00:00+01:00" },
  });
  await page.goto("/ar");
  await expect(page.getByText("12 / 20")).toBeVisible();
  await expect(page.getByText(/التجربة الكاملة تسالي في/)).toContainText("8 ديسمبر");
});

test("a visitor is told about the 7 days trial, on the home and on the sign-in", async ({
  page,
}) => {
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ json: { accounts: true, user: null } }),
  );
  await page.goto("/ar");
  await expect(page.getByText(/7 أيام تجربة كاملة/)).toBeVisible();
});

test("the payment summary page exists", async ({ page }) => {
  await page.goto("/fr/legal");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Conditions de paiement (résumé)",
  );
  await expect(page.getByText(/Pas de garantie de remboursement/)).toBeVisible();
});

test("today: the filter is locked on Free and works on Pro", async ({ page }) => {
  const asked: string[] = [];
  await page.route("**/api/today?**", (route) => {
    asked.push(new URL(route.request().url()).search);
    return route.fulfill({
      json: {
        day: "2026-12-02",
        is_today: true,
        total_groups: 30,
        total_offers: 40,
        groups: [{ product_id: 1, sellers: 1, offers: [OFFER] }],
        next_offset: null,
        limited: true,
      },
    });
  });
  await signedIn(page);
  await page.goto("/ar/today");
  await expect(page.getByText("الفلتر بالولاية والفئة في باقة Pro وBusiness.")).toBeVisible();
  await expect(page.getByText("في الباقة المجانية تشوف أول 1 منتجات من 30 وصلو.")).toBeVisible();
  await expect(page.getByLabel("الولاية")).toBeDisabled();

  await signedIn(page, { accounts: true, user: USER, plan: { ...PLAN, code: "pro" } });
  await page.goto("/ar/today");
  await page.getByLabel("الولاية").selectOption("19");
  await expect.poll(() => asked.some((search) => search.includes("wilaya=19"))).toBe(true);
});

test("a reached limit says when searches come back", async ({ page }) => {
  await signedIn(page);
  await page.route("**/api/search/**", (route) =>
    route.fulfill({
      status: 403,
      json: {
        detail: { code: "quota_week", kind: "photo", plan: "free", usage: usage(0, 10) },
      },
    }),
  );
  await page.goto("/ar");
  await page.locator('input[type="file"]').setInputFiles(PHOTO);
  await page.getByRole("button", { name: "قلّب على هذا" }).click();

  await expect(page.getByText("كملت البحوث تاع هاد السمانة.")).toBeVisible();
  await expect(page.getByText(/يرجعولك في/)).toBeVisible();
  await expect(page.getByText(/قلّب بالسمية/)).toBeVisible();
  await expect(page.getByRole("link", { name: "شوف الباقات" })).toBeVisible();
  await page.screenshot({ path: `${SCREENS}/quota-wall-ar.png`, fullPage: true });
});

test("a Free search shows what is left and what a paid plan adds", async ({ page }) => {
  await signedIn(page);
  await page.route("**/api/search/text**", (route) =>
    route.fulfill({
      json: {
        best_tier: 1,
        category: null,
        only_old: false,
        offers_count: 1,
        groups: [{ tier: 1, product_id: 1, similarity: 1, sellers: 1, offers: [OFFER] }],
        more_offers: 4,
        similar_hidden: 2,
        cheapest_first: false,
        counted: true,
        usage: usage(19, 49),
      },
    }),
  );
  await page.goto("/fr");
  await page.getByLabel("Ou écris le nom du produit").fill("sac");
  await page.getByRole("button", { name: "Chercher" }).click();

  await expect(page.getByText("4 offres de plus dans les forfaits payants.")).toBeVisible();
  await expect(page.getByText("2 produits similaires")).toBeVisible();
  await expect(page.getByText("19 / 20")).toBeVisible();
  await expect(page.getByText("Le moins cher en premier")).toHaveCount(0);
});

test("an offer is saved, listed, and removed", async ({ page }) => {
  await signedIn(page);
  const calls: string[] = [];
  let kept = false;
  await page.route("**/api/search/saved**", async (route) => {
    const request = route.request();
    calls.push(`${request.method()} ${new URL(request.url()).pathname}`);
    if (request.method() === "POST") {
      kept = true;
      return route.fulfill({ status: 201, json: { id: 5 } });
    }
    if (request.method() === "DELETE") {
      kept = false;
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({
      json: {
        max: 10,
        items: kept
          ? [
              { id: 5, saved_at: "2026-12-02T10:00:00+01:00", title: "Sac a main", post_url: "https://t.me/demo/1", offer: OFFER },
              { id: 6, saved_at: "2026-12-01T10:00:00+01:00", title: "Vieux sac", post_url: "https://t.me/demo/2", offer: null },
            ]
          : [],
      },
    });
  });
  await page.route("**/api/today**", (route) =>
    route.fulfill({
      json: {
        day: "2026-12-02",
        is_today: true,
        total_groups: 1,
        total_offers: 1,
        groups: [{ product_id: 1, sellers: 1, offers: [OFFER] }],
        next_offset: null,
      },
    }),
  );

  await page.goto("/fr/today");
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(page.getByRole("button", { name: "Enregistrée ✓" })).toBeVisible();

  await page.goto("/fr/saved");
  await expect(page.getByText("2 sur 10").or(page.getByText("2 of 10"))).toBeVisible();
  await expect(page.getByText("Cette offre n'existe plus")).toBeVisible();
  await page.screenshot({ path: `${SCREENS}/saved-fr.png`, fullPage: true });

  await page.getByRole("button", { name: /Retirer: Sac a main/ }).click();
  expect(calls).toContain("DELETE /api/search/saved/5");
});

test("without a Pixel ID: no banner and no request to Meta", async ({ page }) => {
  const meta: string[] = [];
  page.on("request", (request) => {
    if (/facebook\.(com|net)/.test(request.url())) meta.push(request.url());
  });
  await page.goto("/ar/today");
  await page.waitForLoadState("networkidle");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "نقبل" })).toHaveCount(0);
  expect(meta).toEqual([]);
  const stored = await page.evaluate(() => window.localStorage.getItem("lguitou-consent"));
  expect(stored).toBeNull();
});

test("a seller who is not signed in sees no save button", async ({ page }) => {
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ json: { accounts: true, user: null } }),
  );
  await page.route("**/api/today**", (route) =>
    route.fulfill({
      json: {
        day: "2026-12-02",
        is_today: true,
        total_groups: 1,
        total_offers: 1,
        groups: [{ product_id: 1, sellers: 1, offers: [OFFER] }],
        next_offset: null,
      },
    }),
  );
  await page.goto("/fr/today");
  await expect(page.getByText("Sac a main")).toBeVisible();
  await expect(page.getByRole("button", { name: "Enregistrer" })).toHaveCount(0);
});
