// The one Pixel of the page. Every call does nothing without a Pixel ID, and
// nothing before the visitor accepted (lib/pixel.ts).

import { createPixel, validId, type EventName, type Pixel } from "./pixel.ts";

const ID = process.env.NEXT_PUBLIC_META_PIXEL_ID;

export const pixelConfigured = validId(ID);

let pixel: Pixel | null = null;

function current(): Pixel | null {
  if (!pixelConfigured || typeof window === "undefined") return null;
  pixel ??= createPixel(ID as string, document, window as never);
  return pixel;
}

export function enablePixel(): void {
  current()?.load();
}

export function disablePixel(): void {
  current()?.revoke();
}

export function track(name: EventName, params?: Record<string, unknown>): void {
  current()?.track(name, params);
}
