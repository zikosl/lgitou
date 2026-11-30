// The search screens on a phone, with SYNTHETIC API answers.

import { fileURLToPath } from "node:url";

import { expect, test, type Page } from "@playwright/test";

const PHOTO = fileURLToPath(new URL("../public/icon-512.png", import.meta.url));
const SCREENS = "test-results/screens";

const offer = (id: number, values: object = {}) => ({
  id,
  product_id: 1,
  title: "SYNTHETIC حقيبة يد نسائية",
  price_dzd: 1200,
  price_unit: "piece",
  units_per_price: null,
  piece_price_dzd: 1200,
  min_qty: 6,
  min_qty_unit: null,
  variants: {},
  wilaya_code: 19,
  posted_at: "2026-11-29T10:00:00+01:00",
  age_days: 1,
  old: false,
  channel: "synthetic_channel",
  post_url: `https://t.me/synthetic_channel/${id}`,
  wholesaler: null,
  verified: false,
  contact_phones: ["+213550000000"],
  contact_handle: "@synthetic_seller",
  image_url: "/images/synthetic.png",
  ...values,
});

const RESULTS = {
  best_tier: 1,
  category: null,
  only_old: false,
  offers_count: 6,
  groups: [
    {
      tier: 1,
      product_id: 1,
      similarity: 0.97,
      sellers: 4,
      offers: [
        offer(1, { price_dzd: 950, piece_price_dzd: 950, variants: { sizes: ["M", "L"] } }),
        offer(2, {
          price_dzd: 12000, price_unit: "dozen", units_per_price: null,
          piece_price_dzd: 1000, wilaya_code: 12, min_qty_unit: "carton",
        }),
        offer(3, { price_dzd: 30000, price_unit: "carton", piece_price_dzd: null }),
        offer(4, {
          price_dzd: null, price_unit: null, piece_price_dzd: null, min_qty: null,
          contact_handle: "javascript:alert(1)", contact_phones: [],
        }),
      ],
    },
    {
      tier: 2,
      product_id: null,
      similarity: 0.84,
      sellers: 1,
      offers: [offer(5, { product_id: null, old: true, age_days: 41 })],
    },
  ],
};

const EMPTY = {
  best_tier: 5, category: null, only_old: false, offers_count: 0, groups: [],
};

async function answer(page: Page, body: object, status = 200) {
  const seen: { url: string; method: string; type: string; bytes: number }[] = [];
  // Every offer photo is the same synthetic picture.
  await page.route("**/api/images/**", (route) => route.fulfill({ path: PHOTO }));
  await page.route("**/api/search/**", async (route) => {
    const request = route.request();
    seen.push({
      url: request.url(),
      method: request.method(),
      type: (await request.headerValue("content-type")) ?? "",
      bytes: request.postDataBuffer()?.length ?? 0,
    });
    await route.fulfill({ status, json: body });
  });
  return seen;
}

// Next.js has an alert of its own (the route announcer): ours is the notice.
const problem = (page: Page) => page.locator('.notice[role="alert"]');

// Where the first and the last digit of a number are drawn. A number must read
// from left to right even inside Arabic text.
async function readsLeftToRight(page: Page, selector: string) {
  const [first, last] = await page.locator(selector).first().evaluate((element) => {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const digits: number[] = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = node.textContent ?? "";
      for (let at = 0; at < text.length; at += 1) {
        if (!/[0-9]/.test(text[at])) continue;
        const range = document.createRange();
        range.setStart(node, at);
        range.setEnd(node, at + 1);
        digits.push(range.getBoundingClientRect().x);
      }
    }
    return [digits[0], digits[digits.length - 1]];
  });
  expect(first, selector).toBeLessThan(last);
}

async function noSideScroll(page: Page) {
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(extra).toBeLessThanOrEqual(0);
}

test("the start page is Arabic, right to left, and fits the phone", async ({ page }) => {
  let bytes = 0;
  page.on("requestfinished", async (request) => {
    bytes += (await request.sizes()).responseBodySize;
  });
  await page.goto("/");

  await expect(page).toHaveURL(/\/ar$/);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("صوّرها… لقيتو");
  await expect(page.getByText("التصويرة اللي تقلب بيها ما تتحفظش.")).toBeVisible();
  await expect(page.getByText("ما تخلص حتى عربون")).toBeVisible();
  // The two ways to search are above the fold.
  await expect(page.getByText("صوّر ولا اختار من الغاليري")).toBeInViewport();
  await expect(page.getByRole("searchbox")).toBeInViewport();
  await noSideScroll(page);
  await page.waitForLoadState("networkidle");
  console.log(`start page: ${Math.round(bytes / 1024)} KB transferred`);
  await page.screenshot({ path: `${SCREENS}/home-ar.png`, fullPage: true });
});

test("a search by name shows groups, prices and contacts", async ({ page }) => {
  const seen = await answer(page, RESULTS);
  await page.goto("/ar");

  await page.getByRole("searchbox").fill("  chanta ");
  await page.getByRole("button", { name: "قلّب" }).click();

  await expect(page.getByRole("heading", { name: "لقيناه عند 4 جملاجية" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "موديل قريب" })).toBeVisible();
  expect(new URL(seen[0].url).searchParams.get("q")).toBe("chanta");
  const cards = page.locator(".offer");
  await expect(cards).toHaveCount(4); // three of the first product, one close
  await expect(cards.first()).toContainText("950 دج");
  await expect(cards.nth(1)).toContainText("يعني 1 000 دج للحبة");
  await expect(cards.nth(2)).toContainText("العدد ما مكتوبش");
  await expect(cards.nth(3)).toContainText("عرض قديم (قبل 41 يوم)");
  await expect(cards.first().getByRole("link", { name: /عيّط/ })).toHaveAttribute(
    "href", "tel:+213550000000",
  );
  await expect(cards.first().getByRole("link", { name: "Telegram" })).toHaveAttribute(
    "href", "https://t.me/synthetic_seller",
  );
  await expect(cards.first().getByRole("link", { name: "شوف البوست" })).toHaveAttribute(
    "href", "https://t.me/synthetic_channel/1",
  );
  await noSideScroll(page);
  await readsLeftToRight(page, ".offer:nth-child(2) .price bdi"); // 12 000
  await readsLeftToRight(page, ".contact.call bdi"); // 0550 00 00 00
  await page.screenshot({ path: `${SCREENS}/results-ar.png`, fullPage: true });

  await page.getByRole("button", { name: "شوف العروض الكل (4)" }).click();
  await expect(cards).toHaveCount(5);
  const unpriced = cards.nth(3);
  await expect(unpriced).toContainText("السعر ما مكتوبش");
  // A value that is not a known address never becomes a link.
  await expect(page.locator('a[href^="javascript"]')).toHaveCount(0);

  await page.goBack();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("صوّرها… لقيتو");
});

test("a photo is cropped on the phone and only the small picture is sent", async ({ page }) => {
  const seen = await answer(page, RESULTS);
  await page.goto("/ar");

  await page.locator('input[type="file"]').setInputFiles(PHOTO);
  await expect(page.getByRole("heading", { name: /قص المنتج/ })).toBeVisible();
  const box = page.getByRole("group", { name: "حرّك المربع" });
  await expect(box).toBeVisible();
  const before = await box.boundingBox();
  const corner = page.getByRole("button", { name: /\(se\)/ });
  const from = (await corner.boundingBox())!;
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(from.x - 60, from.y - 60, { steps: 5 });
  await page.mouse.up();
  const after = await box.boundingBox();
  expect(after!.width).toBeLessThan(before!.width - 30);
  await page.screenshot({ path: `${SCREENS}/crop-ar.png`, fullPage: true });

  await page.getByRole("button", { name: "قلّب على هذا" }).click();

  await expect(page.getByRole("heading", { name: "لقيناه عند 4 جملاجية" })).toBeVisible();
  expect(seen).toHaveLength(1);
  expect(seen[0].method).toBe("POST");
  expect(seen[0].type).toBe("image/webp");
  expect(seen[0].bytes).toBeGreaterThan(0);
  expect(seen[0].bytes).toBeLessThanOrEqual(60 * 1024);

  await page.goBack();
  await expect(page.locator('input[type="file"]')).toBeAttached();
});

test("a file that is not a picture gets a clear message", async ({ page }) => {
  await page.goto("/ar");

  await page.locator('input[type="file"]').setInputFiles({
    name: "broken.png", mimeType: "image/png", buffer: Buffer.from("not a picture"),
  });

  await expect(problem(page)).toContainText("ما قدرناش نقراو هاد التصويرة");
});

test("nothing found", async ({ page }) => {
  await answer(page, EMPTY);
  await page.goto("/ar");

  await page.getByRole("searchbox").fill("tracteur");
  await page.keyboard.press("Enter");

  await expect(page.getByRole("heading", { name: "ما لقيناهوش اليوم." })).toBeVisible();
  await page.screenshot({ path: `${SCREENS}/empty-ar.png`, fullPage: true });
});

test("without the same product, the page says so first", async ({ page }) => {
  const close = {
    best_tier: 2, category: null, only_old: false, offers_count: 1,
    groups: [{ ...RESULTS.groups[1], offers: [offer(5, { product_id: null })] }],
  };
  await answer(page, close);
  await page.goto("/ar");

  await page.locator('input[type="file"]').setInputFiles(PHOTO);
  await page.getByRole("button", { name: "قلّب على هذا" }).click();

  await expect(page.getByText("ما لقيناش نفس المنتج اليوم.")).toBeVisible();
  await page.screenshot({ path: `${SCREENS}/close-ar.png`, fullPage: true });
});

test("errors say what to do, and a network error can be retried", async ({ page }) => {
  let calls = 0;
  await page.route("**/api/search/**", async (route) => {
    calls += 1;
    if (calls === 1) await route.abort();
    else await route.fulfill({ json: EMPTY });
  });
  await page.goto("/ar");

  await page.getByRole("searchbox").fill("sac");
  await page.keyboard.press("Enter");
  await expect(problem(page)).toContainText("ما كاش كونيكسيون");
  await page.screenshot({ path: `${SCREENS}/error-ar.png`, fullPage: true });
  await page.getByRole("button", { name: "عاود" }).click();

  await expect(page.getByRole("heading", { name: "ما لقيناهوش اليوم." })).toBeVisible();
});

test("photo search unavailable", async ({ page }) => {
  await answer(page, { detail: { code: "photo_search_unavailable" } }, 503);
  await page.goto("/ar");

  await page.locator('input[type="file"]').setInputFiles(PHOTO);
  await page.getByRole("button", { name: "قلّب على هذا" }).click();

  await expect(problem(page)).toContainText("قلّب بالسمية");
});

for (const [lang, heading] of [
  ["fr", "Trouvé chez 4 grossistes"],
  ["en", "Found at 4 wholesalers"],
]) {
  test(`${lang} reads left to right`, async ({ page }) => {
    await answer(page, RESULTS);
    await page.goto(`/${lang}`);

    await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
    await page.getByRole("searchbox").fill("sac");
    await page.keyboard.press("Enter");

    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
    await noSideScroll(page);
    await page.screenshot({ path: `${SCREENS}/results-${lang}.png`, fullPage: true });
  });
}

test("the number can be copied and the minimum says its unit is unsure", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await answer(page, RESULTS);
  await page.goto("/ar");
  await page.getByRole("searchbox").fill("sac");
  await page.keyboard.press("Enter");

  const card = page.locator(".offer").first();
  await expect(card).toContainText("الأقل: 6 (تأكد: حبة، دزينة ولا كرطونة؟)");
  await expect(page.locator(".offer").filter({ hasText: "الأقل: 6 كرطونات" })).toHaveCount(1);
  await card.getByRole("button", { name: "انسخ النيمرو" }).click();
  await expect(card.getByRole("button", { name: "تنسخ" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("0550000000");
});

test("a tap enlarges the offer photo and back returns to the results", async ({ page }) => {
  await answer(page, RESULTS);
  await page.goto("/ar");
  await page.getByRole("searchbox").fill("sac");
  await page.keyboard.press("Enter");

  await page.getByRole("button", { name: /كبّر التصويرة/ }).first().click();
  const viewer = page.getByRole("dialog");
  await expect(viewer).toBeVisible();
  const large = (await viewer.locator("img").boundingBox())!;
  // The synthetic photo is square: both sides must grow, not only the width.
  expect(large.width).toBeGreaterThan(300);
  expect(large.height).toBeGreaterThan(300);
  await page.screenshot({ path: `${SCREENS}/zoom-ar.png` });

  await page.goBack();
  await expect(viewer).toHaveCount(0);
  await expect(page.locator(".offer").first()).toBeVisible();

  await page.getByRole("button", { name: /كبّر التصويرة/ }).first().click();
  await page.getByRole("button", { name: "سكّر" }).click();
  await expect(viewer).toHaveCount(0);
  await expect(page.locator(".offer").first()).toBeVisible();
});

test("the same photo can be cropped again from the results", async ({ page }) => {
  const seen = await answer(page, EMPTY);
  await page.goto("/ar");
  await page.locator('input[type="file"]').setInputFiles(PHOTO);
  await page.getByRole("button", { name: "قلّب على هذا" }).click();
  await expect(page.getByRole("heading", { name: "ما لقيناهوش اليوم." })).toBeVisible();

  await page.getByRole("button", { name: "عاود قص التصويرة" }).click();
  await expect(page.getByRole("heading", { name: /قص المنتج/ })).toBeVisible();
  await page.getByRole("button", { name: "قلّب على هذا" }).click();
  await expect(page.getByRole("heading", { name: "ما لقيناهوش اليوم." })).toBeVisible();
  expect(seen).toHaveLength(2);

  await page.goBack();
  await expect(page.locator('input[type="file"]')).toBeAttached();
});

test("an unknown language is not found", async ({ page }) => {
  const response = await page.goto("/es");

  expect(response?.status()).toBe(404);
});
