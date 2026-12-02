// The consent of the Meta Pixel, with a FAKE Pixel ID and the network of Meta cut.
// Needs a build made with the fake ID, so it runs only while the (git-ignored)
// file web/.env.production.local holds it:
//   echo NEXT_PUBLIC_META_PIXEL_ID=123456789012345 > .env.production.local
//   npm run build && npm run e2e -- e2e/consent.spec.ts
// Then delete the file and build again: the normal build has no Pixel.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { expect, test, type Page } from "@playwright/test";

const FAKE_ID = "123456789012345";
let built = false;
try {
  built = readFileSync(
    fileURLToPath(new URL("../.env.production.local", import.meta.url)),
    "utf8",
  ).includes(FAKE_ID);
} catch {
  built = false;
}
test.skip(!built, "needs a build with a fake Pixel ID");

const SCREENS = "test-results/screens";

// Every request to Meta is recorded and answered with an empty script.
async function cutMeta(page: Page) {
  const seen: string[] = [];
  await page.route(/facebook\.(com|net)/, (route) => {
    seen.push(route.request().url());
    return route.fulfill({ contentType: "application/javascript", body: "" });
  });
  return seen;
}

test("nothing goes to Meta before the visitor accepts", async ({ page }) => {
  const seen = await cutMeta(page);
  await page.goto("/ar/today");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(seen).toEqual([]);
  expect(await page.evaluate(() => "fbq" in window)).toBe(false);

  // Both choices have the same size.
  const accept = await page.getByRole("button", { name: "نقبل" }).boundingBox();
  const refuse = await page.getByRole("button", { name: "نرفض" }).boundingBox();
  expect(Math.abs(accept!.width - refuse!.width)).toBeLessThan(2);
  expect(Math.abs(accept!.height - refuse!.height)).toBeLessThan(2);
  await page.screenshot({ path: `${SCREENS}/consent-ar.png`, fullPage: true });
});

test("a refusal keeps Meta out, now and on the next visit", async ({ page }) => {
  const seen = await cutMeta(page);
  await page.goto("/fr/today");
  await page.getByRole("button", { name: "Refuser" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.reload();
  await page.waitForLoadState("networkidle");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(seen).toEqual([]);
  const kept = await page.evaluate(() => JSON.parse(localStorage.getItem("lguitou-consent")!));
  expect(kept).toMatchObject({ choice: "denied", version: 1 });
  expect(typeof kept.at).toBe("string");
});

test("after accepting, the script loads with no automatic matching; withdrawing is possible", async ({
  page,
}) => {
  const seen = await cutMeta(page);
  await page.goto("/fr/today");
  await page.getByRole("button", { name: "Accepter" }).click();
  await expect.poll(() => seen.length).toBeGreaterThan(0);
  expect(seen.every((url) => url.startsWith("https://connect.facebook.net/"))).toBe(true);

  const calls = await page.evaluate(() =>
    (window as unknown as { fbq: { queue: unknown[][] } }).fbq.queue.map((c) => c.slice(0, 3)),
  );
  expect(calls[0]).toEqual(["set", "autoConfig", false]);
  expect(calls[1]).toEqual(["init", "123456789012345"]);
  expect(calls).toContainEqual(["track", "PageView", {}]);

  await page.getByRole("button", { name: "Mes choix cookies" }).click();
  await page.getByRole("button", { name: "Refuser" }).click();
  const after = await page.evaluate(() =>
    (window as unknown as { fbq: { queue: unknown[][] } }).fbq.queue.map((c) => c[0] + ":" + c[1]),
  );
  expect(after).toContain("consent:revoke");
});
