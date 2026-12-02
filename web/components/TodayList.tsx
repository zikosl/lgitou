"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { SearchError, fetchToday, type ErrorCode } from "../lib/api.ts";
import { day, fill, foundAt } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { TodayFeed } from "../lib/types.ts";
import { wilaya } from "../lib/wilayas.ts";
import { ProductGroup } from "./Results.tsx";
import { useMe } from "./useMe.ts";

export function TodayList({ lang, text }: { lang: Lang; text: Dictionary }) {
  const [feed, setFeed] = useState<TodayFeed | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState<ErrorCode | null>(null);
  const { me } = useMe();
  // Accounts off: no plan, no limit.
  const canFilter =
    me?.accounts === false || me?.plan?.code === "pro" || me?.plan?.code === "business";
  const [wilayaCode, setWilayaCode] = useState("");
  const [category, setCategory] = useState("");
  const filters = useRef<{ wilaya?: number; category?: string }>({});
  // Only one page is asked for at a time. A new filter starts over: the answer of the latest ask wins.
  const busy = useRef(false);
  const latest = useRef(0);

  const load = useCallback(async (offset: number) => {
    if (offset > 0 && busy.current) return;
    busy.current = true;
    const mine = ++latest.current;
    setLoading(true);
    setFailed(null);
    try {
      const page = await fetchToday(offset, filters.current);
      if (mine !== latest.current) return;
      setFeed((shown) => {
        // A new day began between two pages: start over with it.
        if (offset === 0 || !shown || shown.day !== page.day) return page;
        // Offers arriving meanwhile push older ones to the next page.
        const seen = new Set(shown.groups.flatMap((g) => g.offers.map((o) => o.id)));
        const added = page.groups.filter((g) => !g.offers.some((o) => seen.has(o.id)));
        return { ...page, groups: [...shown.groups, ...added] };
      });
    } catch (error) {
      if (mine === latest.current) {
        setFailed(error instanceof SearchError ? error.code : "generic");
      }
    } finally {
      if (mine === latest.current) {
        busy.current = false;
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void load(0);
  }, [load]);

  function filter(nextWilaya: string, nextCategory: string) {
    setWilayaCode(nextWilaya);
    setCategory(nextCategory);
    filters.current = {
      wilaya: nextWilaya ? Number(nextWilaya) : undefined,
      category: nextCategory || undefined,
    };
    void load(0);
  }

  return (
    <section aria-live="polite">
      <h1>{text.today.title}</h1>
      <p>{text.today.subtitle}</p>
      <div className="filters">
        <label>
          {text.today.wilaya}
          <select
            value={wilayaCode}
            disabled={!canFilter}
            onChange={(event) => filter(event.target.value, category)}
          >
            <option value="">{text.today.all}</option>
            {Array.from({ length: 58 }, (_, index) => index + 1).map((code) => (
              <option key={code} value={code}>
                {code} · {wilaya(lang, code)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {text.today.category}
          <select
            value={category}
            disabled={!canFilter}
            onChange={(event) => filter(wilayaCode, event.target.value)}
          >
            <option value="">{text.today.all}</option>
            {Object.entries(text.categories).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {!canFilter && me !== null && <p className="hint">{text.today.filterLocked}</p>}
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
          {fill(text.today.limited, { n: feed.groups.length, total: feed.total_groups })}{" "}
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
