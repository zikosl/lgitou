import assert from "node:assert/strict";
import { test } from "node:test";

import { errorCode } from "../lib/api.ts";
import { handleContact, phoneContact, postUrl } from "../lib/contact.ts";
import { MIN_SIDE, START, cut, move, resize } from "../lib/crop.ts";
import {
  age,
  amount,
  day,
  foundAt,
  minimum,
  moment,
  perPiece,
  unit,
} from "../lib/format.ts";
import { fill } from "../lib/format.ts";
import {
  CONSENT_KEY,
  CONSENT_VERSION,
  cleanParams,
  createPixel,
  readConsent,
  validId,
  writeConsent,
} from "../lib/pixel.ts";
import { DICTIONARIES, LANGS, direction } from "../lib/i18n.ts";

function fakePage() {
  const scripts: { src: string }[] = [];
  const doc = {
    cookie: "",
    head: { appendChild: (script: { src: string }) => void scripts.push(script) },
    createElement: () => ({ src: "", async: false }),
  };
  const win: { fbq?: ((...args: unknown[]) => void) & { queue: unknown[] } } = {};
  return { doc: doc as never, win: win as never, scripts, state: win };
}

function memory() {
  const data = new Map<string, string>();
  return {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => void data.set(key, value),
  };
}

test("the pixel loads nothing before it is asked to, and nothing for a bad id", () => {
  const page = fakePage();
  const pixel = createPixel("123456789012345", page.doc, page.win);
  pixel.track("Search");
  assert.equal(page.scripts.length, 0);
  assert.equal(page.state.fbq, undefined);

  const bad = fakePage();
  createPixel("not-an-id", bad.doc, bad.win).load();
  assert.equal(bad.scripts.length, 0);
  assert.equal(validId("not-an-id"), false);
  assert.equal(validId(undefined), false);
});

test("after consent: automatic matching off, then events with no personal data", () => {
  const page = fakePage();
  const pixel = createPixel("123456789012345", page.doc, page.win);
  pixel.load();
  pixel.load();
  assert.equal(page.scripts.length, 1);
  assert.match(page.scripts[0].src, /^https:\/\/connect\.facebook\.net\//);
  pixel.track("Search", { search_string: "sac rouge", email: "a@b.dz" });
  pixel.track("Contact", { phone: "0555123456", url: "https://t.me/x" });
  pixel.track("InitiateCheckout", { value: 990, email: "a@b.dz" });
  const queue = page.state.fbq!.queue as unknown[][];
  assert.deepEqual(queue[0], ["set", "autoConfig", false, "123456789012345"]);
  assert.deepEqual(queue[1], ["init", "123456789012345"]);
  assert.deepEqual(queue.slice(2), [
    ["track", "Search", {}],
    ["track", "Contact", {}],
    ["track", "InitiateCheckout", { value: 990, currency: "DZD" }],
  ]);
});

test("withdrawing stops the events, giving it again restarts them", () => {
  const page = fakePage();
  const pixel = createPixel("123456789012345", page.doc, page.win);
  pixel.load();
  pixel.revoke();
  pixel.track("Search");
  assert.equal(pixel.loaded, false);
  assert.equal(page.scripts.length, 1);
  pixel.load();
  pixel.track("Search");
  const queue = page.state.fbq!.queue as unknown[][];
  assert.deepEqual(
    queue.map((call) => call.slice(0, 2)),
    [["set", "autoConfig"], ["init", "123456789012345"], ["consent", "revoke"], ["consent", "grant"], ["track", "Search"]],
  );
  assert.equal(page.scripts.length, 1);
});

test("the consent keeps its choice, version and date; an old version asks again", () => {
  const store = memory();
  assert.equal(readConsent(store), null);
  writeConsent(store, "denied", new Date("2026-12-02T10:00:00Z"));
  assert.equal(readConsent(store), "denied");
  const kept = JSON.parse(store.getItem(CONSENT_KEY)!);
  assert.deepEqual(kept, {
    choice: "denied",
    version: CONSENT_VERSION,
    at: "2026-12-02T10:00:00.000Z",
  });
  store.setItem(CONSENT_KEY, JSON.stringify({ ...kept, version: CONSENT_VERSION - 1 }));
  assert.equal(readConsent(store), null);
  store.setItem(CONSENT_KEY, "{broken");
  assert.equal(readConsent(store), null);
  assert.deepEqual(cleanParams("InitiateCheckout", { value: -5 }), {});
});

test("fill puts values in and leaves unknown names", () => {
  assert.equal(fill("{n} of {max} {x}", { n: 2, max: 10 }), "2 of 10 {x}");
});

test("the plan and quota codes of the API have a message in every language", () => {
  for (const lang of LANGS) {
    const errors = DICTIONARIES[lang].errors;
    for (const code of ["quota_week", "quota_month", "too_fast", "saved_limit"] as const) {
      assert.ok(errors[code].length > 0, `${lang} ${code}`);
    }
    assert.equal(errorCode(403, "quota_month"), "quota_month");
  }
});
import type { Offer } from "../lib/types.ts";
import { WILAYA_COUNT, wilaya } from "../lib/wilayas.ts";

const offer = (values: Partial<Offer>) =>
  ({ price_unit: null, units_per_price: null, piece_price_dzd: null, ...values }) as Offer;

const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

function paths(value: object, prefix = ""): string[] {
  return Object.entries(value).flatMap(([key, inner]) =>
    typeof inner === "object" ? paths(inner, `${prefix}${key}.`) : [`${prefix}${key}`],
  );
}

test("the three languages have the same texts, none empty", () => {
  for (const lang of LANGS) {
    assert.deepEqual(paths(DICTIONARIES[lang]), paths(DICTIONARIES.ar), lang);
    const values = JSON.stringify(DICTIONARIES[lang]);
    assert.ok(!values.includes('""'), lang);
    // House style: no em dash.
    assert.ok(!values.includes("—"), lang);
  }
});

test("no text promises a hidden price or uses the dropped wording", () => {
  // docs/decisions/0005: a missing price is never called "in private".
  assert.ok(!JSON.stringify(DICTIONARIES.ar).includes("في الخاص"));
});

test("a day is written with the Algerian month names", () => {
  assert.equal(day("ar", "2026-12-01"), spaced("1_ديسمبر"));
  assert.equal(day("ar", "2027-01-31"), spaced("31_جانفي"));
  assert.equal(day("fr", "2026-08-05"), spaced("5_août"));
  assert.equal(day("en", "not a date"), "not a date");
});

test("refusals of the report endpoint have their own message", () => {
  assert.equal(errorCode(429, "too_many_reports"), "too_many_reports");
  assert.equal(errorCode(404, "offer_not_found"), "offer_not_found");
});

test("a moment is shown on the clock of Algiers", () => {
  // 23:30 UTC on 7 December is 00:30 on the 8th in Algiers.
  assert.equal(moment("ar", "2026-12-07T23:30:00+00:00"), spaced("8_ديسمبر 00:30"));
  assert.equal(moment("fr", "2026-12-08T14:05:00+01:00"), spaced("8_décembre 14:05"));
  assert.equal(moment("en", "soon"), "");
});

test("only Arabic is right to left", () => {
  assert.deepEqual(LANGS.map(direction), ["rtl", "ltr", "ltr"]);
});

// A no-break space, as the screens use between digit groups.
const spaced = (text: string) => text.replaceAll("_", "\u00a0");

test("amounts", () => {
  assert.equal(amount(450), "450");
  assert.equal(amount(12500), spaced("12_500"));
  assert.equal(amount(1234567.5), spaced("1_234_567,50"));
});

test("units and the price of one piece", () => {
  const dozen = offer({ price_unit: "dozen", units_per_price: 12, piece_price_dzd: 100 });
  assert.equal(unit("ar", dozen), "للدزينة (12 حبة)");
  assert.equal(unit("fr", dozen), "la douzaine (12 pièces)");
  assert.equal(perPiece("ar", dozen), "يعني 100 دج للحبة");
  assert.equal(unit("ar", offer({ price_unit: "piece", units_per_price: 1 })), "للحبة");
  assert.equal(perPiece("ar", offer({ price_unit: "piece", piece_price_dzd: 9 })), null);
  assert.equal(unit("en", offer({})), "");
  assert.equal(unit("ar", offer({ price_unit: "other" })), "");
});

test("the minimum quantity names its unit only when the post does", () => {
  const least = (min_qty: number | null, min_qty_unit: Offer["min_qty_unit"]) =>
    offer({ min_qty, min_qty_unit });
  assert.equal(minimum("ar", least(100, "piece")), "100 حبة");
  assert.equal(minimum("ar", least(5, "carton")), "5 كرطونات");
  assert.equal(minimum("fr", least(1, "dozen")), "1 douzaine");
  assert.equal(minimum("en", least(2, "pack")), "2 packs");
  assert.equal(minimum("ar", least(6, null)), null);
  assert.equal(minimum("ar", least(6, "other")), null);
  assert.equal(minimum("ar", least(null, "piece")), null);
});

test("ages in Darija", () => {
  assert.deepEqual(
    [0, 1, 2, 3, 10, 11].map((days) => age("ar", days)),
    ["اليوم", "البارح", "قبل يومين", "قبل 3 أيام", "قبل 10 أيام", "قبل 11 يوم"],
  );
  assert.equal(age("fr", 4), "il y a 4 jours");
});

test("number of wholesalers", () => {
  assert.equal(foundAt("ar", 1), "لقيناه عند جملاجي واحد");
  assert.equal(foundAt("ar", 2), "لقيناه عند زوج جملاجية");
  assert.equal(foundAt("ar", 5), "لقيناه عند 5 جملاجية");
  assert.equal(foundAt("ar", 14), "لقيناه عند 14 جملاجي");
});

test("phones", () => {
  assert.deepEqual(phoneContact("+213550123456"), {
    kind: "call",
    label: spaced("0550_12_34_56"),
    href: "tel:+213550123456",
  });
  assert.equal(phoneContact("12 34;<x>").href, null);
});

test("published handles and links", () => {
  assert.equal(handleContact("@synthetic_shop").href, "https://t.me/synthetic_shop");
  assert.equal(handleContact("wa.me/213550000000").kind, "whatsapp");
  assert.equal(
    handleContact("http://www.instagram.com/synthetic").href,
    "https://www.instagram.com/synthetic",
  );
  assert.equal(handleContact("synthetic.shop").href, null);
});

test("nothing else becomes a link", () => {
  for (const value of [
    "javascript:alert(1)",
    "JavaScript://t.me/%0aalert(1)",
    "data:text/html,x",
    "https://evil.invalid/t.me",
    "https://t.me.evil.invalid/x",
    "https://user:pass@t.me/x",
    "https://t.me:8080/x",
    "//evil.invalid",
    "@x",
    "",
  ]) {
    assert.equal(handleContact(value).href, null, value);
    assert.equal(postUrl(value), null, value);
  }
  assert.equal(postUrl("https://t.me/canal_test_1/3"), "https://t.me/canal_test_1/3");
  assert.equal(postUrl("https://instagram.com/x"), null);
});

test("moving the crop box stays inside the photo", () => {
  const moved = move(START, 5, -5);
  near(moved.left + moved.width, 1);
  near(moved.top, 0);
  near(moved.width, START.width);
});

test("resizing keeps the opposite corner and a minimum size", () => {
  const smaller = resize(START, "se", -5, -5);
  near(smaller.left, START.left);
  near(smaller.width, MIN_SIDE);
  near(smaller.height, MIN_SIDE);
  const bigger = resize(START, "nw", -5, -5);
  near(bigger.left, 0);
  near(bigger.top, 0);
  near(bigger.left + bigger.width, START.left + START.width);
});

test("the upload is cut then shrunk, never enlarged", () => {
  const half = { left: 0.5, top: 0, width: 0.5, height: 1 };
  assert.deepEqual(cut(half, 4000, 3000), {
    sx: 2000, sy: 0, sw: 2000, sh: 3000, width: 341, height: 512,
  });
  assert.equal(cut({ left: 0, top: 0, width: 1, height: 1 }, 300, 200).width, 300);
});

test("API errors become messages", () => {
  assert.equal(errorCode(400, "bad_crop"), "bad_image");
  assert.equal(errorCode(413, undefined), "file_too_large");
  assert.equal(errorCode(503, "photo_search_unavailable"), "photo_search_unavailable");
  assert.equal(errorCode(500, "database_unavailable"), "generic");
  assert.equal(errorCode(403, "alert_limit"), "alert_limit");
  assert.equal(errorCode(422, "consent_required"), "consent_required");
  assert.equal(errorCode(503, "bot_not_set"), "bot_not_set");
});

test("wilayas", () => {
  assert.equal(WILAYA_COUNT, 58);
  assert.equal(wilaya("ar", 12), "تبسة");
  assert.equal(wilaya("fr", 19), "Sétif");
  assert.equal(wilaya("ar", 60), "ولاية 60");
});
