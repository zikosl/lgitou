"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { SearchError, fetchSaved, forgetOffer, type ErrorCode } from "../lib/api.ts";
import { postUrl } from "../lib/contact.ts";
import { fill } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { SavedList } from "../lib/types.ts";
import { OfferCard } from "./OfferCard.tsx";

// The offers a seller kept. Only the reference is stored: a live offer is
// shown in full, one that left shows its title and the original post.
export function SavedView({ lang, text }: { lang: Lang; text: Dictionary }) {
  const [list, setList] = useState<SavedList | null>(null);
  const [failed, setFailed] = useState<ErrorCode | null>(null);

  const load = useCallback(async () => {
    setFailed(null);
    try {
      setList(await fetchSaved());
    } catch (error) {
      setFailed(error instanceof SearchError ? error.code : "generic");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function remove(id: number) {
    try {
      await forgetOffer(id);
      setList((shown) =>
        shown ? { ...shown, items: shown.items.filter((item) => item.id !== id) } : shown,
      );
    } catch (error) {
      setFailed(error instanceof SearchError ? error.code : "generic");
    }
  }

  // Inside the card it belongs to: no second list to scroll to.
  const removal = (item: SavedList["items"][number]) => (
    <button
      type="button"
      className="save"
      aria-label={`${text.saved.remove}: ${item.title ?? `#${item.id}`}`}
      onClick={() => void remove(item.id)}
    >
      {text.saved.remove}
    </button>
  );

  return (
    <section aria-live="polite">
      <h1>{text.saved.title}</h1>
      <p className="hint">{text.saved.note}</p>
      {failed === "auth_required" && (
        <p className="notice">
          {text.saved.login} <Link href={`/${lang}/account`}>{text.account.signIn}</Link>
        </p>
      )}
      {failed && failed !== "auth_required" && (
        <div className="notice" role="alert">
          <p>{text.errors[failed]}</p>
          <button type="button" className="primary" onClick={() => void load()}>
            {text.retry}
          </button>
        </div>
      )}
      {!list && !failed && <p className="loading">{text.loading}</p>}
      {list && (
        <>
          <p className="hint">
            <bdi dir="ltr">{fill(text.saved.count, { n: list.items.length, max: list.max })}</bdi>
          </p>
          {list.items.length === 0 && <p className="notice">{text.saved.empty}</p>}
          <ul>
            {list.items.map((item) =>
              item.offer ? (
                <OfferCard
                  key={item.id}
                  lang={lang}
                  text={text}
                  offer={item.offer}
                  removal={removal(item)}
                />
              ) : (
                <li key={item.id} className="offer">
                  {item.title && (
                    <p className="title" dir="auto">
                      {item.title}
                    </p>
                  )}
                  <p className="old-badge">{text.saved.gone}</p>
                  {postUrl(item.post_url) && (
                    <a
                      className="source"
                      href={postUrl(item.post_url)!}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {text.source}
                    </a>
                  )}
                  <div className="actions">{removal(item)}</div>
                </li>
              ),
            )}
          </ul>
        </>
      )}
    </section>
  );
}
