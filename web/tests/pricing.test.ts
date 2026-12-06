import assert from "node:assert/strict";
import { test } from "node:test";

import { DICTIONARIES } from "../lib/i18n.ts";
import { planLines, startChoice } from "../lib/pricing.ts";
import type { ListedPlan } from "../lib/types.ts";

const FREE: ListedPlan = {
  code: "free", accounts: 1, photo_week: 20, photo_month: 50, name_week: 40,
  name_month: 100, offers_per_search: 3, comparison: false, similar_products: false,
  arrived_today_limit: 10, arrived_today_filters: false, alerts_max: 1, saved_max: 10,
  devices_max: 1, trial_days: 7, prices: {}, locked: false,
};

test("a card lists only what the plan holds", () => {
  const text = DICTIONARIES.fr;
  const lines = planLines(text, FREE);
  assert.ok(lines.includes("3 offres par recherche"));
  assert.ok(lines.includes("Arrivages du jour : les 10 premiers produits"));
  assert.ok(!lines.includes(text.pricing.compare));
  assert.ok(!lines.includes(text.pricing.similar));

  const business = planLines(text, {
    ...FREE, code: "business", accounts: 3, offers_per_search: null, comparison: true,
    similar_products: true, arrived_today_limit: null, arrived_today_filters: true,
    devices_max: 2,
  });
  for (const line of [text.pricing.offersAll, text.pricing.compare, text.pricing.deviceTwo]) {
    assert.ok(business.includes(line), line);
  }
  assert.ok(business.some((line) => line.startsWith("3 comptes")));
});

test("what is not built is never listed as a feature", () => {
  for (const text of Object.values(DICTIONARIES)) {
    const lines = planLines(text, { ...FREE, code: "business", comparison: true });
    for (const soon of text.pricing.soon) assert.ok(!lines.includes(soon), soon);
  }
});

test("the address may carry the plan and the duration", () => {
  assert.deepEqual(startChoice("?plan=pro&days=90", 30), { plan: "pro", days: 90 });
  assert.deepEqual(startChoice("", 90), { plan: null, days: 90 });
  assert.deepEqual(startChoice("?plan=free&days=365", 30), { plan: null, days: 30 });
});
