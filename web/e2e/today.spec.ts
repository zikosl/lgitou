// "Arrived today" and the report button on a phone, with SYNTHETIC API answers.

import { fileURLToPath } from "node:url";

import { expect, test, type Page } from "@playwright/test";

const PHOTO = fileURLToPath(new URL("../public/icon-512.png", import.meta.url));
const SCREENS = "test-results/screens";

const offer = (id: number, values: object = {}) => ({
  id,
  product_id: null,
  title: `SYNTHETIC منتج ${id}`,
  price_dzd: 450,
  price_unit: "piece",
  units_per_price: null,
  piece_price_dzd: 450,
  min_qty: null,
  min_qty_unit: null,
  variants: {},
  wilaya_code: 16,
  posted_at: "2026-12-01T08:00:00+01:00",
  age_days: 0,
  old: false,
  channel: "synthetic_channel",
  post_url: `https://t.me/synthetic_channel/${id}`,
  wholesaler: null,
  verified: false,
  contact_phones: ["+213550000000"],
  contact_handle: null,
  image_url: "/images/synthetic.png",
  ...values,
});

const group = (...offers: object[]) => ({
  product_id: null,
  sellers: offers.length,
  offers,
});

const feed = (values: object) => ({
  day: "2026-12-01",
  is_today: true,
  total_groups: 3,
  total_offers: 4,
  groups: [],
  next_offset: null,
  ...values,
});

async function answer(page: Page, pages: Record<string, object>) {
  const asked: string[] = [];
  await page.route("**/api/images/**", (route) => route.fulfill({ path: PHOTO }));
  await page.route("**/api/today?**", async (route) => {
    const offset = new URL(route.request().url()).searchParams.get("offset")!;
    asked.push(offset);
    await route.fulfill({ json: pages[offset] });
  });
  return asked;
}

async function noSideScroll(page: Page) {
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(extra).toBeLessThanOrEqual(0);
}

test("the start page leads to what arrived today, page by page", async ({ page }) => {
  const asked = await answer(page, {
    "0": feed({
      groups: [group(offer(1), offer(2)), group(offer(3))],
      next_offset: 2,
    }),
    // Offer 3 slid to the second page meanwhile: it is not shown twice.
    "2": feed({ groups: [group(offer(3)), group(offer(4))] }),
  });
  await page.goto("/ar");
  await page.getByRole("link", { name: "شوف واش وصل اليوم" }).click();

  await expect(page).toHaveURL(/\/ar\/today$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("وصل اليوم");
  await expect(page.getByRole("heading", { name: "1 ديسمبر" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "لقيناه عند زوج جملاجية" })).toBeVisible();
  await expect(page.locator(".offer")).toHaveCount(3);
  await expect(page.getByText("ما وصل والو اليوم")).toHaveCount(0);
  // The contact is on every card.
  await expect(page.getByRole("link", { name: /عيّط/ })).toHaveCount(3);
  await noSideScroll(page);
  await page.screenshot({ path: `${SCREENS}/today-ar.png`, fullPage: true });

  await page.getByRole("button", { name: "زيد شوف" }).click();
  await expect(page.locator(".offer")).toHaveCount(4);
  await expect(page.getByRole("button", { name: "زيد شوف" })).toHaveCount(0);
  expect(asked.filter((offset) => offset === "2")).toHaveLength(1);
});

test("an older day is never presented as today", async ({ page }) => {
  await answer(page, {
    "0": feed({
      day: "2026-11-29", is_today: false,
      groups: [group(offer(1, { age_days: 2 }))],
    }),
  });
  await page.goto("/ar/today");

  await expect(page.getByText("ما وصل والو اليوم حتى لدروك")).toBeVisible();
  await expect(page.getByRole("heading", { name: "29 نوفمبر" })).toBeVisible();
  await page.screenshot({ path: `${SCREENS}/today-older-ar.png`, fullPage: true });
});

test("an empty week says so", async ({ page }) => {
  await answer(page, {
    "0": feed({
      day: null, is_today: false, total_groups: 0, total_offers: 0,
    }),
  });
  await page.goto("/fr/today");

  await expect(page.getByText("Pas de nouvelle offre cette semaine.")).toBeVisible();
});

test("a failed load can be tried again", async ({ page }) => {
  let calls = 0;
  await page.route("**/api/today?**", async (route) => {
    calls += 1;
    if (calls === 1) await route.fulfill({ status: 503, json: {} });
    else await route.fulfill({ json: feed({ day: null }) });
  });
  await page.goto("/en/today");

  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("No new offer this week.")).toBeVisible();
});

test("an offer is reported with a reason and a note", async ({ page }) => {
  await answer(page, { "0": feed({ groups: [group(offer(7))] }) });
  const sent: { url: string; type: string | null; body: unknown }[] = [];
  await page.route("**/api/offers/*/report", async (route) => {
    const request = route.request();
    sent.push({
      url: new URL(request.url()).pathname,
      type: await request.headerValue("content-type"),
      body: request.postDataJSON(),
    });
    await route.fulfill({ status: 201, json: { received: true } });
  });
  await page.goto("/ar/today");

  await page.getByRole("button", { name: "بلّغ على عرض" }).click();
  const send = page.getByRole("button", { name: "ابعث" });
  // A reason is needed.
  await expect(send).toBeDisabled();
  await page.getByRole("radio", { name: "نشك بلي فيها تحايل" }).check();
  await page.getByRole("textbox").fill("  طلب مني عربون ");
  await noSideScroll(page);
  await page.screenshot({ path: `${SCREENS}/report-ar.png`, fullPage: true });
  await send.click();

  await expect(page.getByRole("status")).toHaveText("وصلنا البلاغ. نشوفوه.");
  expect(sent).toEqual([
    {
      url: "/api/offers/7/report",
      type: "application/json",
      body: { reason: "scam", note: "طلب مني عربون" },
    },
  ]);
});

test("a refused report says why and keeps the form", async ({ page }) => {
  await answer(page, { "0": feed({ groups: [group(offer(7))] }) });
  await page.route("**/api/offers/*/report", (route) =>
    route.fulfill({ status: 429, json: { detail: { code: "too_many_reports" } } }),
  );
  await page.goto("/ar/today");

  await page.getByRole("button", { name: "بلّغ على عرض" }).click();
  await page.getByRole("radio", { name: "السعر غالط" }).check();
  await page.getByRole("button", { name: "ابعث" }).click();

  await expect(page.locator('.report [role="alert"]')).toContainText("بزاف بلاغات");
  await expect(page.getByRole("radio", { name: "السعر غالط" })).toBeChecked();
  await page.getByRole("button", { name: "بطّل" }).click();
  await expect(page.getByRole("button", { name: "بلّغ على عرض" })).toBeVisible();
});
