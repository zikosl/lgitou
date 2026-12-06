"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { sendEvent } from "../lib/events.ts";
import { fill, foundAt, showAll } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Offer, SearchResults } from "../lib/types.ts";
import { OfferCard } from "./OfferCard.tsx";
import { UsageMeter } from "./UsageMeter.tsx";

const SHOWN = 3;

interface Common {
  lang: Lang;
  text: Dictionary;
}

// One product: the same thing at different wholesalers, cheapest first.
export function ProductGroup({
  lang,
  text,
  offers,
  newestFirst = false,
}: Common & { offers: Offer[]; newestFirst?: boolean }) {
  const [all, setAll] = useState(false);
  const shown = all ? offers : offers.slice(0, SHOWN);
  const compared = offers.filter((offer) => offer.price_dzd !== null).length > 1;
  return (
    <div className="group">
      {compared && <p className="hint">{newestFirst ? text.more.newestFirst : text.cheapestFirst}</p>}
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

// Counts the searches that showed nothing. Once per answer, never the words.
function ZeroSeen({ kind, results }: { kind: "photo" | "name"; results: SearchResults }) {
  useEffect(() => {
    sendEvent("search_zero_result_seen", { kind });
  }, [kind, results]);
  return null;
}

export function Results({
  lang,
  text,
  results,
  kind,
}: Common & { results: SearchResults; kind: "photo" | "name" }) {
  const newestFirst = results.cheapest_first === false;
  const moreOffers = results.more_offers ?? 0;
  const similarHidden = results.similar_hidden ?? 0;
  // What a bigger plan would add. Never a fake number: the API counted them.
  const upsell = (moreOffers > 0 || similarHidden > 0) && (
    <div className="notice upsell">
      {moreOffers > 0 && <p>{fill(text.more.offers, { n: moreOffers })}</p>}
      {similarHidden > 0 && <p>{fill(text.more.similar, { n: similarHidden })}</p>}
      <Link href={`/${lang}/pricing`}>{text.more.see}</Link>
    </div>
  );
  const usage = results.usage ? (
    <UsageMeter
      lang={lang}
      text={text}
      label={kind === "photo" ? text.plan.photo : text.plan.name}
      usage={results.usage}
    />
  ) : null;
  if (results.groups.length === 0) {
    return (
      <>
        <ZeroSeen kind={kind} results={results} />
        <div className="notice">
          <h2>{text.notFound}</h2>
          <p>{kind === "photo" ? text.notFoundPhoto : text.notFoundName}</p>
        </div>
        {upsell}
        {usage}
      </>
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
            <ProductGroup
              lang={lang}
              text={text}
              offers={group.offers}
              newestFirst={newestFirst}
            />
          </section>
        );
      })}
      {upsell}
      {usage}
    </>
  );
}
