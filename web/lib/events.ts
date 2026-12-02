// Product events for the dashboard. Fire and forget: a failure is never shown
// and never blocks anything. Properties are fixed words only, like the server
// demands (api/lguitou_api/accounts/events.py): no text, number or email.

export type EventName =
  | "quota_wall_seen"
  | "upgrade_whatsapp_click"
  | "upgrade_panel_open"
  | "save_offer"
  | "search_zero_result_seen"
  | "plan_view";

const ALLOWED: Record<string, readonly (string | number)[]> = {
  plan: ["free", "debutant", "pro", "business"],
  target: ["free", "debutant", "pro", "business"],
  kind: ["photo", "name"],
  window: ["week", "month"],
  days: [30, 90],
  where: ["wall", "panel", "search", "offer", "saved", "today", "plans"],
};

// Keeps only what the server accepts.
export function cleanProps(props: Record<string, unknown> = {}): Record<string, string | number> {
  const clean: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(props)) {
    if ((typeof value === "string" || typeof value === "number") && ALLOWED[key]?.includes(value)) {
      clean[key] = value;
    }
  }
  return clean;
}

export function sendEvent(
  name: EventName,
  props?: Record<string, unknown>,
  send: typeof fetch = fetch,
): void {
  try {
    send("/api/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, props: cleanProps(props) }),
      // Survives the page being left right after the click.
      keepalive: true,
    }).catch(() => {});
  } catch {
    // No fetch, or a refused request: nothing to do.
  }
}
