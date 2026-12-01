import type { Dictionary } from "./i18n.ts";
import type { ReportReason, SearchResults, TodayFeed } from "./types.ts";

export type ErrorCode = keyof Dictionary["errors"];

export class SearchError extends Error {
  code: ErrorCode;

  constructor(code: ErrorCode) {
    super(code);
    this.code = code;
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
  if (code === "bad_query") return "bad_query";
  if (code === "too_many_reports") return "too_many_reports";
  if (code === "offer_not_found") return "offer_not_found";
  return "generic";
}

async function call(url: string, init: RequestInit) {
  let response: Response;
  try {
    response = await fetch(url, { ...init, signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch {
    throw new SearchError("network");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new SearchError(errorCode(response.status, body?.detail?.code));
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

export function fetchToday(offset: number): Promise<TodayFeed> {
  const params = new URLSearchParams({ offset: String(offset) });
  return request<TodayFeed>(`/api/today?${params}`, { method: "GET" });
}

export async function sendReport(
  offerId: number,
  reason: ReportReason,
  note: string,
): Promise<void> {
  const body = await call(`/api/offers/${offerId}/report`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason, note: note || null }),
  });
  if (body?.received !== true) throw new SearchError("generic");
}
