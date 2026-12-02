"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { SearchError, fetchToday, type ErrorCode } from "../lib/api.ts";
import { day, foundAt } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { TodayFeed } from "../lib/types.ts";
import { ProductGroup } from "./Results.tsx";

export function TodayList({ lang, text }: { lang: Lang; text: Dictionary }) {
  const [feed, setFeed] = useState<TodayFeed | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState<ErrorCode | null>(null);
  // Only one page is asked for at a time.
  const busy = useRef(false);

  const load = useCallback(async (offset: number) => {
    if (busy.current) return;
    busy.current = true;
    setLoading(true);
    setFailed(null);
    try {
      const page = await fetchToday(offset);
      setFeed((shown) => {
        // A new day began between two pages: start over with it.
        if (offset === 0 || !shown || shown.day !== page.day) return page;
        // Offers arriving meanwhile push older ones to the next page.
        const seen = new Set(shown.groups.flatMap((g) => g.offers.map((o) => o.id)));
        const added = page.groups.filter((g) => !g.offers.some((o) => seen.has(o.id)));
        return { ...page, groups: [...shown.groups, ...added] };
      });
    } catch (error) {
      setFailed(error instanceof SearchError ? error.code : "generic");
    } finally {
      busy.current = false;
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(0);
  }, [load]);

  return (
    <section aria-live="polite">
      <h1>{text.today.title}</h1>
      <p>{text.today.subtitle}</p>
      {feed && !feed.day && <p className="notice">{text.today.empty}</p>}
      {feed?.day && !feed.is_today && (
        <p className="notice old">{text.today.nothingToday}</p>
      )}
      {feed?.day && (
        <h2 className="tier">
          <bdi>{day(lang, feed.day)}</bdi>
        </h2>
      )}
      {feed?.groups.map((group) => (
        <div key={group.offers[0].id}>
          {group.sellers > 1 && <h3>{foundAt(lang, group.sellers)}</h3>}
          <ProductGroup
            lang={lang}
            text={text}
            offers={group.offers}
            newestFirst={feed.cheapest_first === false}
          />
        </div>
      ))}
      {feed?.limited && (
        <p className="notice upsell">
          <Link href={`/${lang}/account#plans`}>{text.more.see}</Link>
        </p>
      )}
      {loading && <p className="loading">{text.loading}</p>}
      {failed && (
        <div className="notice" role="alert">
          <p>{text.errors[failed]}</p>
          <button
            type="button"
            className="primary"
            onClick={() => void load(feed?.next_offset ?? 0)}
          >
            {text.retry}
          </button>
        </div>
      )}
      {!loading && !failed && feed && feed.next_offset !== null && (
        <button type="button" className="more" onClick={() => void load(feed.next_offset!)}>
          {text.today.more}
        </button>
      )}
    </section>
  );
}
