// Example products of the home page, drawn on a canvas: no remote images and no
// photo of a real wholesaler.

type Draw = (c: CanvasRenderingContext2D, fill: string, accent: string) => void;

export function roundRect(
  c: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  c.beginPath();
  c.moveTo(x + r, y);
  c.arcTo(x + w, y, x + w, y + h, r);
  c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r);
  c.arcTo(x, y, x + w, y, r);
  c.closePath();
}

function box(c: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  roundRect(c, x, y, w, h, r);
  c.fill();
}

function polygon(c: CanvasRenderingContext2D, points: number[][]) {
  c.beginPath();
  points.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
  c.closePath();
  c.fill();
}

// Same order as the product names in home-text.ts.
const SHAPES: Draw[] = [
  // mug
  (c, f, a) => {
    c.fillStyle = f;
    box(c, -50, -40, 80, 86, 12);
    c.lineWidth = 12;
    c.strokeStyle = f;
    c.beginPath();
    c.arc(36, 2, 22, -1.3, 1.3);
    c.stroke();
    c.strokeStyle = a;
    c.lineWidth = 5;
    c.lineCap = "round";
    for (let i = 0; i < 2; i++) {
      c.beginPath();
      c.moveTo(-30 + i * 30, -52);
      c.bezierCurveTo(-38 + i * 30, -62, -22 + i * 30, -70, -30 + i * 30, -80);
      c.stroke();
    }
  },
  // headphones
  (c, f, a) => {
    c.strokeStyle = f;
    c.lineWidth = 12;
    c.lineCap = "round";
    c.beginPath();
    c.arc(0, 4, 48, Math.PI, 0);
    c.stroke();
    c.fillStyle = f;
    box(c, -62, -2, 28, 56, 12);
    box(c, 34, -2, 28, 56, 12);
    c.fillStyle = a;
    box(c, -54, 10, 12, 32, 5);
    box(c, 42, 10, 12, 32, 5);
  },
  // bag
  (c, f, a) => {
    c.strokeStyle = f;
    c.lineWidth = 9;
    c.beginPath();
    c.arc(0, -34, 20, Math.PI, 0);
    c.stroke();
    c.fillStyle = f;
    polygon(c, [[-42, -30], [42, -30], [52, 56], [-52, 56]]);
    c.fillStyle = a;
    box(c, -26, 4, 52, 26, 6);
  },
  // watch
  (c, f, a) => {
    c.fillStyle = f;
    box(c, -20, -78, 40, 40, 8);
    box(c, -20, 38, 40, 40, 8);
    box(c, -36, -44, 72, 88, 22);
    c.fillStyle = a;
    box(c, -26, -34, 52, 68, 14);
    c.strokeStyle = f;
    c.lineWidth = 5;
    c.lineCap = "round";
    c.beginPath();
    c.moveTo(0, 0);
    c.lineTo(0, -20);
    c.moveTo(0, 0);
    c.lineTo(14, 8);
    c.stroke();
  },
  // bottle
  (c, f, a) => {
    c.fillStyle = f;
    box(c, -26, -46, 52, 100, 16);
    box(c, -14, -72, 28, 30, 6);
    c.fillStyle = a;
    box(c, -18, -84, 36, 16, 5);
    c.fillRect(-26, -6, 52, 26);
  },
  // lamp
  (c, f, a) => {
    c.fillStyle = f;
    polygon(c, [[-26, -60], [26, -60], [52, -4], [-52, -4]]);
    c.fillRect(-4, -4, 8, 64);
    box(c, -34, 56, 68, 12, 6);
    c.fillStyle = a;
    c.beginPath();
    c.ellipse(0, -4, 52, 8, 0, 0, 7);
    c.fill();
  },
  // storage box
  (c, f, a) => {
    c.fillStyle = a;
    polygon(c, [[0, -58], [52, -30], [0, -2], [-52, -30]]);
    c.fillStyle = f;
    polygon(c, [[-52, -30], [0, -2], [0, 60], [-52, 32]]);
    c.globalAlpha = 0.7;
    polygon(c, [[52, -30], [0, -2], [0, 60], [52, 32]]);
    c.globalAlpha = 1;
  },
  // phone case
  (c, f, a) => {
    c.fillStyle = f;
    box(c, -38, -66, 76, 132, 16);
    c.fillStyle = a;
    box(c, -26, -52, 52, 104, 8);
    c.fillStyle = f;
    c.beginPath();
    c.arc(-16, -40, 6, 0, 7);
    c.fill();
  },
];

// Background, shape, accent.
export const PALETTES = [
  ["#F5F2E9", "#1B26D9", "#FF5A36"],
  ["#FFD84A", "#0E1473", "#FF5A36"],
  ["#FF5A36", "#070B3B", "#FFD84A"],
  ["#8FA0FF", "#070B3B", "#F5F2E9"],
  ["#0E1473", "#F5F2E9", "#FFD84A"],
] as const;

// Example unit price in dinars and minimum quantity.
export const EXAMPLES = [
  { price: 1450, min: 12 },
  { price: 2100, min: 10 },
  { price: 2300, min: 6 },
  { price: 3200, min: 5 },
  { price: 1900, min: 12 },
  { price: 1250, min: 20 },
  { price: 700, min: 24 },
  { price: 380, min: 50 },
] as const;

export function drawShape(
  c: CanvasRenderingContext2D,
  product: number,
  palette: number,
  x: number,
  y: number,
  scale: number,
) {
  const [, fill, accent] = PALETTES[palette];
  c.save();
  c.translate(x, y);
  c.scale(scale, scale);
  SHAPES[product](c, fill, accent);
  c.restore();
}

// A square tile: background and product.
export function drawTile(
  canvas: HTMLCanvasElement,
  product: number,
  palette: number,
  scale = canvas.width / 190,
) {
  const c = canvas.getContext("2d");
  if (!c) return;
  c.fillStyle = PALETTES[palette][0];
  c.fillRect(0, 0, canvas.width, canvas.height);
  drawShape(c, product, palette, canvas.width / 2, canvas.height * 0.52, scale);
}
