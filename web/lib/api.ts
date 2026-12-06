import type { Dictionary } from "./i18n.ts";
import type {
  AlertList,
  Login,
  Me,
  ReportReason,
  SavedList,
  SearchResults,
  TodayFeed,
  Founding,
  PriceList,
  Upgrade,
} from "./types.ts";

export type ErrorCode = keyof Dictionary["errors"];

export class SearchError extends Error {
  code: ErrorCode;
  // What the API says besides the code.
  detail: Record<string, unknown>;

  constructor(code: ErrorCode, detail: Record<string, unknown> = {}) {
    super(code);
    this.code = code;
    this.detail = detail;
  }
}

const TIMEOUT_MS = 25_000;

// The code the user is told about, from the code of the API.
export function errorCode(status: number, code: unknown): ErrorCode {
  if (code === "bad_image" || code === "empty_file" || code === "bad_crop") {
    return "bad_image";
  }
  if (code === "file_too_large" || status === 413) return "file_too_large";
  if (code === "photo_search_unavailable") return "photo_search_unavailable";
  return KNOWN.find((known) => known === code) ?? "generic";
}

// Codes of the API that have a message of their own.
const KNOWN = [
  "bad_query",
  "too_many_reports",
  "offer_not_found",
  "auth_required",
  "bad_email",
  "bad_code",
  "too_many_codes",
  "email_unavailable",
  "service_unavailable",
  "device_limit",
  "device_accounts_limit",
  "quota_week",
  "quota_month",
  "too_fast",
  "saved_limit",
  "plan_required",
  "saved_not_found",
  "accounts_off",
  "alert_limit",
  "alert_not_found",
  "consent_required",
  "bot_not_set",
  "empty_query",
] as const;

async function call(url: string, init: RequestInit) {
  let response: Response;
  try {
    response = await fetch(url, { ...init, signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch {
    throw new SearchError("network");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new SearchError(errorCode(response.status, body?.detail?.code), body?.detail);
  }
  return body;
}

// An answer that holds a list of product groups.
async function request<T = SearchResults>(url: string, init: RequestInit): Promise<T> {
  const body = await call(url, init);
  if (!body || !Array.isArray(body.groups)) throw new SearchError("generic");
  return body as T;
}

export function searchPhoto(photo: Blob): Promise<SearchResults> {
  return request("/api/search/photo", {
    method: "POST",
    headers: { "Content-Type": photo.type || "image/jpeg" },
    body: photo,
  });
}

export function searchName(query: string): Promise<SearchResults> {
  const params = new URLSearchParams({ q: query });
  return request(`/api/search/text?${params}`, { method: "GET" });
}

function post(url: string, body?: object) {
  return call(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
}

export async function fetchMe(): Promise<Me> {
  const body = await call("/api/auth/me", { method: "GET" });
  if (typeof body?.accounts !== "boolean") throw new SearchError("generic");
  return body as Me;
}

export async function requestCode(email: string): Promise<void> {
  const body = await post("/api/auth/otp/request", { email });
  if (body?.sent !== true) throw new SearchError("generic");
}

export async function verifyCode(email: string, code: string): Promise<Login> {
  const body = await post("/api/auth/otp/verify", { email, code });
  if (!body?.user) throw new SearchError("generic");
  return body as Login;
}

export async function logout(): Promise<void> {
  await post("/api/auth/logout");
}

export async function deleteAccount(): Promise<void> {
  await post("/api/auth/account/delete", { confirm: "delete" });
}

export function fetchToday(
  offset: number,
  filters: { wilaya?: number; category?: string } = {},
): Promise<TodayFeed> {
  const params = new URLSearchParams({ offset: String(offset) });
  if (filters.wilaya) params.set("wilaya", String(filters.wilaya));
  if (filters.category) params.set("category", filters.category);
  return request<TodayFeed>(`/api/today?${params}`, { method: "GET" });
}

export async function fetchUpgrade(): Promise<Upgrade> {
  const body = await call("/api/auth/upgrade", { method: "GET" });
  if (typeof body?.current !== "string") throw new SearchError("generic");
  return body as Upgrade;
}

export async function fetchFounding(): Promise<Founding> {
  const body = await call("/api/auth/founding", { method: "GET" });
  if (typeof body?.taken !== "number") throw new SearchError("generic");
  return body as Founding;
}

export async function fetchPlans(): Promise<PriceList> {
  const body = await call("/api/auth/plans", { method: "GET" });
  if (!body || !Array.isArray(body.plans)) throw new SearchError("generic");
  return body as PriceList;
}

export async function fetchSaved(): Promise<SavedList> {
  const body = await call("/api/search/saved", { method: "GET" });
  if (!body || !Array.isArray(body.items)) throw new SearchError("generic");
  return body as SavedList;
}

export async function saveOffer(offerId: number): Promise<number> {
  const body = await post("/api/search/saved", { offer_id: offerId });
  if (typeof body?.id !== "number") throw new SearchError("generic");
  return body.id;
}

export async function forgetOffer(savedId: number): Promise<void> {
  await call(`/api/search/saved/${savedId}`, { method: "DELETE" });
}

export async function fetchAlerts(): Promise<AlertList> {
  const body = await call("/api/search/alerts", { method: "GET" });
  if (!body || !Array.isArray(body.items)) throw new SearchError("generic");
  return body as AlertList;
}

export async function createAlert(query: string): Promise<void> {
  await post("/api/search/alerts", { query });
}

export async function deleteAlert(id: number): Promise<void> {
  await call(`/api/search/alerts/${id}`, { method: "DELETE" });
}

// consent comes from the checkbox: without it the API refuses (422).
export async function linkTelegram(consent: boolean): Promise<string> {
  const body = await post("/api/search/telegram/link", { consent });
  if (typeof body?.url !== "string" || !body.url.startsWith("https://t.me/")) {
    throw new SearchError("generic");
  }
  return body.url;
}

export async function unlinkTelegram(): Promise<void> {
  await call("/api/search/telegram/link", { method: "DELETE" });
}

export async function sendReport(
  offerId: number,
  reason: ReportReason,
  note: string,
): Promise<void> {
  const body = await post(`/api/offers/${offerId}/report`, {
    reason,
    note: note || null,
  });
  if (body?.received !== true) throw new SearchError("generic");
}
