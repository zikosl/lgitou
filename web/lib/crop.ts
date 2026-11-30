// The crop box, in fractions of the upright photo.

export interface Box {
  left: number;
  top: number;
  width: number;
  height: number;
}

export type Corner = "nw" | "ne" | "sw" | "se";

export const CORNERS: Corner[] = ["nw", "ne", "sw", "se"];
export const MIN_SIDE = 0.15;
export const START: Box = { left: 0.08, top: 0.08, width: 0.84, height: 0.84 };
// Longest side of the photo that is uploaded (package-final section 12).
export const UPLOAD_SIDE = 512;

const clamp = (value: number, low: number, high: number) =>
  Math.min(high, Math.max(low, value));

export function move(box: Box, dx: number, dy: number): Box {
  return {
    ...box,
    left: clamp(box.left + dx, 0, 1 - box.width),
    top: clamp(box.top + dy, 0, 1 - box.height),
  };
}

// Drag one corner; the opposite corner stays where it is.
export function resize(box: Box, corner: Corner, dx: number, dy: number): Box {
  let { left, top } = box;
  let right = left + box.width;
  let bottom = top + box.height;
  if (corner.endsWith("w")) left = clamp(left + dx, 0, right - MIN_SIDE);
  else right = clamp(right + dx, left + MIN_SIDE, 1);
  if (corner.startsWith("n")) top = clamp(top + dy, 0, bottom - MIN_SIDE);
  else bottom = clamp(bottom + dy, top + MIN_SIDE, 1);
  return { left, top, width: right - left, height: bottom - top };
}

// The pixels to cut and the size to upload. Photos are never enlarged.
export function cut(box: Box, width: number, height: number, side = UPLOAD_SIDE) {
  const sx = Math.round(box.left * width);
  const sy = Math.round(box.top * height);
  const sw = Math.max(1, Math.min(width - sx, Math.round(box.width * width)));
  const sh = Math.max(1, Math.min(height - sy, Math.round(box.height * height)));
  const scale = Math.min(1, side / Math.max(sw, sh));
  return {
    sx,
    sy,
    sw,
    sh,
    width: Math.max(1, Math.round(sw * scale)),
    height: Math.max(1, Math.round(sh * scale)),
  };
}
