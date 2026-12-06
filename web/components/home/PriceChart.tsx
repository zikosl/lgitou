"use client";

import { useEffect, useRef, useState } from "react";

import { fill, price } from "../../lib/format.ts";
import type { HomeText } from "../../lib/home-text.ts";
import type { Lang } from "../../lib/i18n.ts";

const DAYS = 30;
const COLORS = ["#FFD84A", "#FF5A36", "#8FA0FF"];
const round = (value: number) => Math.round(value / 10) * 10;
// Example series, always the same: seller B publishes a cheaper offer on day 20.
const SERIES = [
  Array.from({ length: DAYS }, (_, d) => round(1840 - d * 6 + Math.sin(d * 2.3) * 25)),
  Array.from({ length: DAYS }, (_, d) => round(1710 + Math.sin(d * 1.7) * 20 - (d >= 19 ? 150 : 0))),
  Array.from({ length: DAYS }, (_, d) => round(1960 - Math.max(0, d - 8) * 8 + Math.sin(d) * 30)),
];
const NEW_OFFER = { seller: 1, day: 19 };
const MIN = 1450;
const MAX = 2080;

function draw(canvas: HTMLCanvasElement, day: number) {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  if (canvas.width !== Math.round(width * ratio)) canvas.width = Math.round(width * ratio);
  if (canvas.height !== Math.round(height * ratio)) canvas.height = Math.round(height * ratio);
  const c = canvas.getContext("2d");
  if (!c) return;
  c.setTransform(ratio, 0, 0, ratio, 0, 0);
  c.clearRect(0, 0, width, height);
  const left = 46;
  const right = 30;
  const top = 34;
  const bottom = 28;
  const x = (i: number) => left + ((width - left - right) * i) / (DAYS - 1);
  const y = (value: number) => top + (height - top - bottom) * (1 - (value - MIN) / (MAX - MIN));
  c.direction = "ltr";
  c.font = '500 11px "DM Mono", monospace';
  c.textAlign = "right";
  c.fillStyle = "rgba(245,242,233,.65)";
  c.strokeStyle = "rgba(245,242,233,.14)";
  c.lineWidth = 1;
  for (let value = 1500; value <= 2000; value += 250) {
    c.beginPath();
    c.moveTo(left, y(value));
    c.lineTo(width - 6, y(value));
    c.stroke();
    c.fillText(String(value), left - 8, y(value) + 4);
  }
  c.textAlign = "center";
  for (let d = 0; d < DAYS; d += 5) c.fillText(String(d + 1), x(d), height - 8);
  // Back to front, each line a little behind the one before: depth without 3D.
  c.lineJoin = "round";
  c.lineCap = "round";
  for (let k = 2; k >= 0; k--) {
    const line = new Path2D();
    SERIES[k].forEach((value, i) => {
      if (i === 0) line.moveTo(x(i) + k * 8, y(value) - k * 10);
      else line.lineTo(x(i) + k * 8, y(value) - k * 10);
    });
    const area = new Path2D(line);
    area.lineTo(x(DAYS - 1) + k * 8, height - bottom - k * 10);
    area.lineTo(x(0) + k * 8, height - bottom - k * 10);
    area.closePath();
    const shade = c.createLinearGradient(0, top, 0, height - bottom);
    shade.addColorStop(0, `${COLORS[k]}55`);
    shade.addColorStop(1, `${COLORS[k]}00`);
    c.fillStyle = shade;
    c.fill(area);
    c.strokeStyle = COLORS[k];
    c.lineWidth = 3;
    c.stroke(line);
  }
  c.setLineDash([5, 5]);
  c.strokeStyle = "rgba(245,242,233,.7)";
  c.lineWidth = 1.5;
  c.beginPath();
  c.moveTo(x(day), top - 10);
  c.lineTo(x(day), height - bottom);
  c.stroke();
  c.setLineDash([]);
  SERIES.forEach((values, k) => {
    c.beginPath();
    c.arc(x(day) + k * 8, y(values[day]) - k * 10, 6, 0, 7);
    c.fillStyle = COLORS[k];
    c.fill();
    c.lineWidth = 3;
    c.strokeStyle = "#0E1473";
    c.stroke();
  });
}

export function PriceChart({ lang, home }: { lang: Lang; home: HomeText }) {
  const text = home.time;
  const canvas = useRef<HTMLCanvasElement>(null);
  const [day, setDay] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    draw(element, day);
    const resize = new ResizeObserver(() => draw(element, day));
    resize.observe(element);
    return () => resize.disconnect();
  }, [day]);

  // Starts by itself when seen, stops when it leaves the screen.
  const wanted = useRef(true);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) wanted.current = false;
    const element = canvas.current;
    if (!element) return;
    const seen = new IntersectionObserver(
      (entries) => setPlaying(entries[0].isIntersecting && wanted.current),
      { threshold: 0.45 },
    );
    seen.observe(element);
    return () => seen.disconnect();
  }, []);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => setDay((d) => (d + 1) % DAYS), 450);
    return () => window.clearInterval(timer);
  }, [playing]);

  const lowest = Math.min(...SERIES.map((values) => values[day]));
  const arrived = day >= NEW_OFFER.day && day < NEW_OFFER.day + 4;

  return (
    <section className="time">
      <div className="wrap">
        <div className="section-head">
          <h2>
            {text.title} <span>{text.titleEnd}</span>
          </h2>
          <p>{text.intro}</p>
        </div>
        <div className="panel">
          <div className="controls">
            <button
              type="button"
              onClick={() => {
                wanted.current = !playing;
                setPlaying(!playing);
              }}
            >
              {playing ? text.pause : text.play}
            </button>
            <input
              type="range"
              min={0}
              max={DAYS - 1}
              value={day}
              dir="ltr"
              aria-label={text.slider}
              onChange={(event) => {
                wanted.current = false;
                setPlaying(false);
                setDay(Number(event.target.value));
              }}
            />
            <output>
              {text.day} {day + 1}
            </output>
          </div>
          <canvas ref={canvas} role="img" aria-label={text.chart} />
          <ul className="chips">
            {SERIES.map((values, k) => {
              const change = ((values[day] - values[0]) / values[0]) * 100;
              return (
                <li key={COLORS[k]} className={values[day] === lowest ? "low" : undefined}>
                  <span className="chip-name">
                    <i style={{ background: COLORS[k] }} />
                    {text.sellers[k]}
                    {values[day] === lowest && <em>{text.best}</em>}
                  </span>
                  <bdi className="chip-price">{price(lang, values[day])}</bdi>
                  <span className="chip-change">
                    <bdi dir="ltr">
                      {change > 0 ? "+" : ""}
                      {change.toFixed(1)}%
                    </bdi>{" "}
                    {text.since}
                  </span>
                </li>
              );
            })}
          </ul>
          <p className={`arrival${arrived ? " on" : ""}`}>
            {arrived
              ? fill(text.alert, {
                  seller: text.sellers[NEW_OFFER.seller],
                  price: `⁨${price(lang, SERIES[NEW_OFFER.seller][NEW_OFFER.day])}⁩`,
                })
              : text.quiet}
          </p>
          <p className="chart-note">{text.note}</p>
        </div>
      </div>
    </section>
  );
}
