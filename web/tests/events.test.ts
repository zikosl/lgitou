import assert from "node:assert/strict";
import { test } from "node:test";

import { cleanProps, sendEvent } from "../lib/events.ts";

test("events keep only fixed words", () => {
  assert.deepEqual(
    cleanProps({ kind: "photo", days: 30, email: "a@b.test", where: "x", plan: ["pro"] }),
    { kind: "photo", days: 30 },
  );
});

test("an event is sent with keepalive and clean props", () => {
  const calls: { url: unknown; init: RequestInit }[] = [];
  const ok = ((url: unknown, init: RequestInit) => {
    calls.push({ url, init });
    return Promise.resolve(new Response(null, { status: 204 }));
  }) as typeof fetch;
  sendEvent("quota_wall_seen", { window: "week", phone: "0550" }, ok);
  assert.equal(calls[0].url, "/api/events");
  assert.equal(calls[0].init.keepalive, true);
  assert.deepEqual(JSON.parse(calls[0].init.body as string), {
    name: "quota_wall_seen",
    props: { window: "week" },
  });
});

test("a failing or throwing fetch is swallowed", async () => {
  sendEvent("plan_view", {}, (() => Promise.reject(new Error("down"))) as typeof fetch);
  sendEvent("plan_view", {}, (() => {
    throw new Error("no fetch");
  }) as typeof fetch);
  await new Promise((resolve) => setTimeout(resolve, 5));
});
