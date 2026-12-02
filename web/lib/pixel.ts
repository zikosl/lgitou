// Meta Pixel behind a consent (docs/decisions/0009, P7).
//
// Without a Pixel ID nothing happens, not even the banner. With one, the script
// is not loaded before the visitor accepts. Events carry no words of a search,
// no e-mail, no phone number and no URL: only an event name and, for the
// checkout, a value in DZD. Automatic matching and automatic events are off.

export const CONSENT_KEY = "lguitou-consent";
// Raise it when the text of the banner changes: everyone is asked again.
export const CONSENT_VERSION = 1;

export type Choice = "granted" | "denied";

export interface StoredConsent {
  choice: Choice;
  version: number;
  at: string;
}

export interface KeyValueStore {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export function validId(value: string | undefined): value is string {
  return typeof value === "string" && /^\d{8,20}$/.test(value);
}

export function readConsent(store: KeyValueStore): Choice | null {
  try {
    const raw = store.getItem(CONSENT_KEY);
    if (!raw) return null;
    const found = JSON.parse(raw) as Partial<StoredConsent>;
    if (found.version !== CONSENT_VERSION) return null;
    return found.choice === "granted" || found.choice === "denied" ? found.choice : null;
  } catch {
    return null;
  }
}

// The choice, its version and its date are kept.
export function writeConsent(store: KeyValueStore, choice: Choice, now = new Date()): void {
  const value: StoredConsent = { choice, version: CONSENT_VERSION, at: now.toISOString() };
  try {
    store.setItem(CONSENT_KEY, JSON.stringify(value));
  } catch {
    // Storage refused: the choice lasts until the page is closed.
  }
}

export const EVENTS = [
  "PageView",
  "Search",
  "CompleteRegistration",
  "Contact",
  "InitiateCheckout",
] as const;
export type EventName = (typeof EVENTS)[number];

// Only these parameters leave the page, and only on the checkout.
export function cleanParams(
  name: EventName,
  params: Record<string, unknown> = {},
): Record<string, string | number> {
  if (name !== "InitiateCheckout") return {};
  const out: Record<string, string | number> = {};
  if (typeof params.value === "number" && Number.isFinite(params.value) && params.value >= 0) {
    out.value = params.value;
    out.currency = "DZD";
  }
  return out;
}

type Fbq = ((...args: unknown[]) => void) & {
  queue: unknown[];
  push: unknown;
  loaded: boolean;
  version: string;
};

interface PixelWindow {
  fbq?: Fbq;
  _fbq?: Fbq;
}

export interface Pixel {
  load(): void;
  track(name: EventName, params?: Record<string, unknown>): void;
  revoke(): void;
  readonly loaded: boolean;
}

export function createPixel(
  id: string,
  doc: Pick<Document, "createElement" | "head" | "cookie">,
  win: PixelWindow,
): Pixel {
  let loaded = false;
  // Withdrawn after being given: nothing is sent until it is given again.
  let withdrawn = false;
  return {
    get loaded() {
      return loaded && !withdrawn;
    },
    load() {
      if (!validId(id)) return;
      if (loaded) {
        if (withdrawn && win.fbq) win.fbq("consent", "grant");
        withdrawn = false;
        return;
      }
      loaded = true;
      const fbq = ((...args: unknown[]) => {
        fbq.queue.push(args);
      }) as Fbq;
      fbq.queue = [];
      fbq.push = fbq;
      fbq.loaded = true;
      fbq.version = "2.0";
      win.fbq = fbq;
      win._fbq = fbq;
      // No automatic events, no automatic matching of form fields.
      fbq("set", "autoConfig", false, id);
      fbq("init", id);
      const script = doc.createElement("script");
      script.async = true;
      script.src = "https://connect.facebook.net/en_US/fbevents.js";
      doc.head.appendChild(script);
    },
    track(name, params) {
      if (!loaded || withdrawn || !win.fbq) return;
      win.fbq("track", name, cleanParams(name, params));
    },
    revoke() {
      if (!loaded || withdrawn || !win.fbq) return;
      withdrawn = true;
      win.fbq("consent", "revoke");
      // The cookies of Meta, on our own domain.
      for (const cookie of ["_fbp", "_fbc"]) {
        doc.cookie = `${cookie}=; Max-Age=0; Path=/`;
      }
    },
  };
}
