"use client";

import { useEffect, useRef } from "react";

import { EXAMPLES } from "../../lib/art.ts";
import { price } from "../../lib/format.ts";
import type { HomeText } from "../../lib/home-text.ts";
import type { Lang } from "../../lib/i18n.ts";
import { Tile } from "./Tile.tsx";

// "How it works": three flat layers seen from above, which part while scrolling.
export function Layers({ lang, home }: { lang: Lang; home: HomeText }) {
  const section = useRef<HTMLElement>(null);
  const stack = useRef<HTMLDivElement>(null);
  const text = home.how;

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let waiting = 0;
    function update() {
      waiting = 0;
      if (!section.current || !stack.current) return;
      const rect = section.current.getBoundingClientRect();
      const away = Math.abs(rect.top + rect.height / 2 - window.innerHeight / 2);
      const near = Math.max(0, 1 - away / (window.innerHeight * 0.9));
      const reach = window.innerWidth < 900 ? 80 : 130;
      stack.current.style.setProperty("--gap", `${20 + near * reach}px`);
    }
    function scroll() {
      if (!waiting) waiting = requestAnimationFrame(update);
    }
    window.addEventListener("scroll", scroll, { passive: true });
    update();
    return () => {
      cancelAnimationFrame(waiting);
      window.removeEventListener("scroll", scroll);
    };
  }, []);

  return (
    <section className="how" ref={section}>
      <div className="wrap how-grid">
        <div>
          <h2>
            {text.title} <span>{text.titleEnd}</span>
          </h2>
          <ol>
            {text.steps.map((step, index) => (
              <li key={step.name}>
                <b>0{index + 1}</b>
                <div>
                  <h3>{step.name}</h3>
                  <p>{step.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
        <div className="iso-box" aria-hidden="true">
          <div className="iso" ref={stack}>
            <div className="layer">
              <span>01 · {text.steps[0].name}</span>
              <Tile product={0} palette={0} size={300} />
            </div>
            <div className="layer">
              <span>
                02 · {text.steps[1].name} · {home.example}
              </span>
              <dl>
                <dt>{text.price}</dt>
                <dd>
                  <bdi>{price(lang, EXAMPLES[0].price)}</bdi>
                </dd>
                <dt>{text.min}</dt>
                <dd>
                  {EXAMPLES[0].min} {home.pieces}
                </dd>
                <dt>{text.age}</dt>
                <dd>{text.today}</dd>
              </dl>
            </div>
            <div className="layer">
              <span>03 · {text.steps[2].name}</span>
              <p>{text.channel}</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
