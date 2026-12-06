"use client";

import { useEffect, useRef, useState } from "react";

import { EXAMPLES } from "../../lib/art.ts";
import { price } from "../../lib/format.ts";
import type { HomeText } from "../../lib/home-text.ts";
import type { Lang } from "../../lib/i18n.ts";
import type { SceneHandle } from "./scene.ts";
import { Tile } from "./Tile.tsx";

const FALLBACK = [0, 1, 3, 2, 4, 5];

// CSS cards first (and for good without WebGL); the 3D scene replaces them once
// the page is loaded and the phone is idle.
export function HeroStage({ lang, home }: { lang: Lang; home: HomeText }) {
  const host = useRef<HTMLDivElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const scene = useRef<SceneHandle>(null);
  const [ready, setReady] = useState(false);
  const [chosen, setChosen] = useState<number | null>(null);

  useEffect(() => {
    let gone = false;
    let timer = 0;
    const small = window.matchMedia("(max-width: 820px)").matches;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const events = ["pointerdown", "scroll", "keydown"] as const;

    async function load() {
      window.clearTimeout(timer);
      events.forEach((name) => window.removeEventListener(name, load));
      if (gone || scene.current) return;
      try {
        // The card prices are drawn on canvases: the fonts come first.
        const [{ createScene }] = await Promise.all([
          import("./scene.ts"),
          document.fonts.load('600 24px "Readex Pro"', "دج 1"),
          document.fonts.load('500 13px "DM Mono"', "DZ-01"),
        ]);
        if (gone || scene.current || !host.current || !tip.current) return;
        scene.current = createScene({
          host: host.current,
          tip: tip.current,
          label: (product) => `${home.products[product]} · ${price(lang, EXAMPLES[product].price)}`,
          price: (product) => price(lang, EXAMPLES[product].price),
          onSelect: setChosen,
          reduced,
          small,
        });
        setReady(true);
      } catch {
        // No WebGL or no network for the script: the CSS cards stay.
      }
    }

    // A phone waits for the first touch, or a few quiet seconds.
    function schedule() {
      timer = window.setTimeout(load, small ? 3500 : 300);
      if (small) events.forEach((name) => window.addEventListener(name, load, { passive: true }));
    }

    if (document.readyState === "complete") schedule();
    else window.addEventListener("load", schedule, { once: true });

    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      scene.current?.clear();
      setChosen(null);
    };
    window.addEventListener("keydown", escape);

    return () => {
      gone = true;
      window.clearTimeout(timer);
      window.removeEventListener("load", schedule);
      window.removeEventListener("keydown", escape);
      events.forEach((name) => window.removeEventListener(name, load));
      scene.current?.dispose();
      scene.current = null;
    };
  }, [lang, home]);

  return (
    <div className="stage">
      <div className="stage-canvas" ref={host} />
      {!ready && (
        <ul className="stage-cards">
          {FALLBACK.map((product, index) => (
            <li key={product}>
              <button type="button" onClick={() => setChosen(product)}>
                <Tile product={product} palette={index % 5} size={160} />
                <span className="visually-hidden">{home.products[product]} </span>
                <bdi>{price(lang, EXAMPLES[product].price)}</bdi>
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="stage-tip" ref={tip} aria-hidden="true" />
      <p className="stage-hint">
        {home.hint} · {home.example}
      </p>
      <div className="found" aria-live="polite">
        {chosen !== null && (
          <aside>
            <button
              type="button"
              className="found-close"
              aria-label={home.close}
              onClick={() => {
                scene.current?.clear();
                setChosen(null);
              }}
            >
              ×
            </button>
            <p className="found-title">{home.found}</p>
            <p className="found-name">{home.products[chosen]}</p>
            <dl>
              <dt>{home.foundPrice}</dt>
              <dd>
                <bdi>{price(lang, EXAMPLES[chosen].price)}</bdi>
              </dd>
              <dt>{home.foundMin}</dt>
              <dd>
                {EXAMPLES[chosen].min} {home.pieces}
              </dd>
            </dl>
            <small>{home.foundNote}</small>
          </aside>
        )}
      </div>
    </div>
  );
}
