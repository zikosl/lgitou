// Screenshots of every page, phone and desktop, for docs/review.
// Run: node web/scripts/shots.mjs <base url> <folder> [prefix]
import { mkdirSync } from "node:fs";

import { chromium } from "@playwright/test";

const [base = "http://127.0.0.1:3100", out = "shots", prefix = "shot"] = process.argv.slice(2);
const PAGES = ["", "/today", "/pricing", "/account", "/saved", "/alerts"];
const SIZES = { mobile: { width: 390, height: 844 }, desktop: { width: 1366, height: 800 } };

mkdirSync(out, { recursive: true });
const browser = await chromium.launch({
  args: ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"],
});
for (const [size, viewport] of Object.entries(SIZES)) {
  for (const lang of ["ar", "fr", "en"]) {
    const context = await browser.newContext({ viewport, isMobile: size === "mobile" });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("response", (r) => r.status() >= 400 && errors.push(r.status() + " " + new URL(r.url()).pathname));
    // French and English: the home and the prices are enough to check the direction.
    for (const path of lang === "ar" ? PAGES : ["", "/pricing"]) {
      await page.goto(`${base}/${lang}${path}`, { waitUntil: "load" });
      await page.waitForTimeout(path === "" ? 4500 : 1500);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      );
      const name = `${prefix}-${size}-${lang}${path.replace("/", "-") || "-home"}`;
      await page.screenshot({ path: `${out}/${name}.jpg`, type: "jpeg", quality: 55 });
      if (path === "") {
        await page.screenshot({
          path: `${out}/${name}-full.jpg`,
          type: "jpeg",
          quality: 45,
          fullPage: true,
        });
      }
      console.log(name, `overflow=${overflow}`, errors.splice(0).join(" | ") || "no errors");
    }
    await context.close();
  }
}
await browser.close();
