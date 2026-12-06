"use client";

import { useEffect, useRef } from "react";

import { drawTile } from "../../lib/art.ts";

export function Tile({
  product,
  palette,
  size,
}: {
  product: number;
  palette: number;
  size: number;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    if (canvas.current) drawTile(canvas.current, product, palette);
  }, [product, palette, size]);
  return <canvas ref={canvas} width={size} height={size} aria-hidden="true" />;
}
