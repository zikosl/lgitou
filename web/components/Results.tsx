"use client";

import { useState } from "react";

import { foundAt, showAll } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Offer, SearchResults } from "../lib/types.ts";
import { OfferCard } from "./OfferCard.tsx";

const SHOWN = 3;

interface Common {
  lang: Lang;
  text: Dictionary;
}

// One product: the same thing at different wholesalers, cheapest first.
export function ProductGroup({ lang, text, offers }: Common & { offers: Offer[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? offers : offers.slice(0, SHOWN);
  const compared = offers.filter((offer) => offer.price_dzd !== null).length > 1;
  return (
    <div className="group">
      {compared && <p className="hint">{text.cheapestFirst}</p>}
      <ul>
        {shown.map((offer) => (
          <OfferCard key={offer.id} lang={lang} text={text} offer={offer} />
        ))}
      </ul>
      {offers.length > SHOWN && (
        <button type="button" className="more" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? text.showLess : showAll(lang, offers.length)}
        </button>
      )}
    </div>
  );
}

export function Results({
  lang,
  text,
  results,
  kind,
}: Common & { results: SearchResults; kind: "photo" | "name" }) {
  if (results.groups.length === 0) {
    return (
      <div className="notice">
        <h2>{text.notFound}</h2>
        <p>{kind === "photo" ? text.notFoundPhoto : text.notFoundName}</p>
      </div>
    );
  }
  const category = results.category
    ? text.categories[results.category as keyof Dictionary["categories"]]
    : undefined;

  return (
    <>
      {results.best_tier > 1 && <p className="notice">{text.noExact}</p>}
      {results.only_old && <p className="notice old">{text.onlyOld}</p>}
      {results.groups.map((group, index) => {
        const first = group.tier !== results.groups[index - 1]?.tier;
        return (
          <section key={`${group.product_id ?? "o"}-${group.offers[0].id}`}>
            {first && group.tier > 1 && (
              <h2 className="tier">
                {group.tier === 2 && text.tier2}
                {group.tier === 3 && text.tier3}
                {group.tier === 4 && (category ? `${text.tier4}: ${category}` : text.tier4)}
              </h2>
            )}
            {group.tier === 1 && <h2>{foundAt(lang, group.sellers)}</h2>}
            <ProductGroup lang={lang} text={text} offers={group.offers} />
          </section>
        );
      })}
    </>
  );
}
