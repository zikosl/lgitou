// Crop and shrink the photo on the phone: only that small picture is sent.

import { cut, type Box } from "./crop.ts";

// Target size of an upload (package-final section 12).
const TARGET_BYTES = 60 * 1024;
const QUALITIES = [0.82, 0.7, 0.6, 0.5];

const encode = (canvas: HTMLCanvasElement, type: string, quality: number) =>
  new Promise<Blob | null>((done) => canvas.toBlob(done, type, quality));

export async function cropPhoto(file: Blob, box: Box): Promise<Blob> {
  // The bitmap is turned upright from the EXIF data, like the preview.
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  try {
    const area = cut(box, bitmap.width, bitmap.height);
    const canvas = document.createElement("canvas");
    canvas.width = area.width;
    canvas.height = area.height;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("no canvas");
    context.fillStyle = "#fff";
    context.fillRect(0, 0, area.width, area.height);
    context.imageSmoothingQuality = "high";
    context.drawImage(
      bitmap,
      area.sx, area.sy, area.sw, area.sh,
      0, 0, area.width, area.height,
    );
    let smallest: Blob | null = null;
    for (const quality of QUALITIES) {
      let blob = await encode(canvas, "image/webp", quality);
      // Some browsers cannot write WebP and answer with a big PNG.
      if (blob?.type !== "image/webp") blob = await encode(canvas, "image/jpeg", quality);
      if (!blob) break;
      smallest = blob;
      if (blob.size <= TARGET_BYTES) break;
    }
    if (!smallest) throw new Error("no picture");
    return smallest;
  } finally {
    bitmap.close();
  }
}
