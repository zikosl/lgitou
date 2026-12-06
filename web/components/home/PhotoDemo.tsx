"use client";

import { useEffect, useRef, useState } from "react";

import { EXAMPLES } from "../../lib/art.ts";
import { price } from "../../lib/format.ts";
import type { HomeText } from "../../lib/home-text.ts";
import type { Lang } from "../../lib/i18n.ts";
import { Tile } from "./Tile.tsx";

const PICKS = [
  { product: 0, palette: 1 },
  { product: 1, palette: 2 },
  { product: 3, palette: 3 },
];
// Fixed example rows: price factor, similarity, minimum factor. Cheapest first.
const ROWS = [
  { factor: 0.86, match: 92, min: 2 },
  { factor: 0.94, match: 97, min: 1 },
  { factor: 1.02, match: 86, min: 0.5 },
  { factor: 1.1, match: 79, min: 4 },
];

// An example of a search, clearly marked: no request, no quota.
export function PhotoDemo({
  lang,
  home,
  onOwn,
}: {
  lang: Lang;
  home: HomeText;
  onOwn: () => void;
}) {
  const [pick, setPick] = useState(0);
  const [scanning, setScanning] = useState(false);
  const timer = useRef(0);
  const text = home.demo;
  const { product, palette } = PICKS[pick];

  useEffect(() => () => window.clearTimeout(timer.current), []);

  function scan(next: number) {
    setPick(next);
    window.clearTimeout(timer.current);
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    setScanning(true);
    timer.current = window.setTimeout(() => setScanning(false), 1500);
  }

  return (
    <section className="demo">
      <div className="wrap">
        <div className="section-head">
          <h2>{text.title}</h2>
          <p>{text.intro}</p>
        </div>
        <div className="demo-grid">
          <div>
            <div className={`viewfinder${scanning ? " scanning" : ""}`}>
              <Tile product={product} palette={palette} size={480} />
              <i className="corner a" />
              <i className="corner b" />
              <i className="corner c" />
              <i className="corner d" />
              <i className="laser" />
            </div>
            <div className="picks" role="group" aria-label={text.pick}>
              {PICKS.map((item, index) => (
                <button
                  key={item.product}
                  type="button"
                  aria-label={home.products[item.product]}
                  aria-pressed={index === pick}
                  onClick={() => scan(index)}
                >
                  <Tile product={item.product} palette={item.palette} size={160} />
                </button>
              ))}
            </div>
            <div className="demo-actions">
              <button type="button" onClick={() => scan(pick)} disabled={scanning}>
                {text.run}
              </button>
              <button type="button" className="sign" onClick={onOwn}>
                {text.own}
              </button>
            </div>
          </div>
          <div>
            <div className="demo-results-head">
              <h3 aria-live="polite">{scanning ? text.scanning : text.results}</h3>
              <span className="tag">{text.tag}</span>
            </div>
            <ol className={scanning ? "busy" : undefined} key={pick}>
              {ROWS.map((row, index) => (
                <li key={row.match} style={{ animationDelay: `${index * 90}ms` }}>
                  <Tile product={product} palette={(palette + index) % 5} size={128} />
                  <div>
                    <b>
                      {home.products[product]}
                      {index === 0 && ` · ${text.cheapest}`}
                    </b>
                    <span className="demo-meta">
                      {text.seller} {index + 1} · {text.min}{" "}
                      {Math.max(5, Math.round(EXAMPLES[product].min * row.min))}
                    </span>
                    <span
                      className="match"
                      role="img"
                      aria-label={`${text.match} ${row.match}%`}
                    >
                      <i style={{ width: `${row.match}%` }} />
                    </span>
                  </div>
                  <bdi className="demo-price">
                    {price(lang, Math.round((EXAMPLES[product].price * row.factor) / 10) * 10)}
                  </bdi>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </section>
  );
}
