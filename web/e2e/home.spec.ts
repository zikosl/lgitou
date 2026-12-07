// The home page: example cards, 3D scene and its fallbacks.
import { expect, test, type Page } from "@playwright/test";

const noAccounts = (page: Page) =>
  page.route("**/api/auth/me", (route) => route.fulfill({ json: { accounts: false } }));

// Records which downloaded scripts hold three.js.
function watchThree(page: Page) {
  const found: string[] = [];
  page.on("response", async (response) => {
    if (!response.url().endsWith(".js")) return;
    const body = await response.text().catch(() => "");
    if (body.includes("WebGLRenderer")) found.push(response.url());
  });
  return found;
}

test("the 3D scene loads on the home and a card opens the example panel", async ({ page }) => {
  await noAccounts(page);
  // Still cards: the same place at every run.
  await page.emulateMedia({ reducedMotion: "reduce" });
  const three = watchThree(page);
  await page.goto("/fr");
  const canvas = page.locator(".stage-canvas canvas");
  await expect(canvas).toBeVisible({ timeout: 15_000 });
  // The bodies are read after the fact: the canvas can show before the list is filled.
  await expect.poll(() => three.length).toBeGreaterThan(0);
  await canvas.scrollIntoViewIfNeeded();
  const box = (await canvas.boundingBox())!;
  const panel = page.locator(".found aside");
  // Taps across the box until one lands on a card.
  for (let i = 1; i < 36 && (await panel.count()) === 0; i++) {
    await canvas.click({
      position: { x: (box.width * (i % 6 || 3)) / 6, y: (box.height * Math.ceil(i / 6)) / 8 },
    });
  }
  await expect(panel).toContainText("Trouvé");
  await expect(panel).toContainText("pas une vraie offre");
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
});

test("without WebGL the CSS cards stay and open the same panel", async ({ page }) => {
  await noAccounts(page);
  await page.addInitScript(() => {
    const real = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string) {
      return kind.startsWith("webgl") ? null : real.call(this, kind);
    } as typeof real;
  });
  await page.goto("/ar");
  // Past the delay after which a phone loads the scene.
  await page.waitForTimeout(5000);
  await expect(page.locator(".stage-canvas canvas")).toHaveCount(0);
  await page.locator(".stage-cards button").first().click();
  await expect(page.locator(".found aside")).toContainText("لقيتو!");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth),
  ).toBeLessThanOrEqual(0);
});

test("the example search is marked as one and sends no search", async ({ page }) => {
  await noAccounts(page);
  const searches: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/search/")) searches.push(request.url());
  });
  await page.goto("/fr");
  await page.getByRole("button", { name: "Lancer l'exemple" }).click();
  await expect(page.locator(".demo .tag")).toHaveText("exemples");
  await expect(page.locator(".demo li")).toHaveCount(4);
  expect(searches).toEqual([]);
});

test("other pages do not download three.js", async ({ page }) => {
  await noAccounts(page);
  await page.route("**/api/today**", (route) => route.fulfill({ status: 500, json: {} }));
  const three = watchThree(page);
  await page.goto("/fr/today");
  await page.waitForTimeout(4000);
  expect(three).toEqual([]);
});
