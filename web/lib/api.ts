import type { Dictionary } from "./i18n.ts";
import type { SearchResults } from "./types.ts";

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
  return "generic";
}

async function request(url: string, init: RequestInit): Promise<SearchResults> {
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
  if (!body || !Array.isArray(body.groups)) throw new SearchError("generic");
  return body as SearchResults;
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
