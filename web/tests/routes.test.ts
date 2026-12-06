// Every address the web app calls exists in the API. The browser tests answer in
// place of the API, so a wrong path would pass them.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");

// "{offer_id}" and "${offerId}" both become "*".
const shape = (path: string) => path.replace(/\$?\{[^}]*\}/g, "*").replace(/\?.*$/, "");

function routes(file: string): string[] {
  const source = read(file);
  const prefixes = new Map(
    [...source.matchAll(/^(\w*router) = APIRouter\((?:prefix="([^"]*)")?\)/gm)].map(
      (match) => [match[1], match[2] ?? ""] as const,
    ),
  );
  return [...source.matchAll(/@(\w*router)\.(?:get|post|put|delete)\(\s*"([^"]+)"/g)].map(
    (match) => shape((prefixes.get(match[1]) ?? "") + match[2]),
  );
}

test("the web app only calls addresses the API has", () => {
  const known = new Set([
    ...routes("../../api/lguitou_api/accounts/api.py"),
    ...routes("../../api/lguitou_api/search/api.py"),
  ]);
  const called = ["../lib/api.ts", "../lib/events.ts"].flatMap((file) =>
    [...read(file).matchAll(/["`]\/api(\/[^"`]*)["`]/g)].map((match) =>
      // "?${params}" is a query, not a part of the path.
      shape(match[1].replace(/\?.*$/, "")),
    ),
  );
  assert.ok(called.length > 10);
  assert.deepEqual(
    called.filter((path) => !known.has(path)),
    [],
  );
});
