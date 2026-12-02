"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  SearchError,
  createAlert,
  deleteAlert,
  fetchAlerts,
  linkTelegram,
  unlinkTelegram,
  type ErrorCode,
} from "../lib/api.ts";
import { fill } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { AlertList } from "../lib/types.ts";

// Arrival alerts. The consent box comes BEFORE the Telegram link: without it
// no chat is linked (the API refuses too).
export function AlertsView({ lang, text }: { lang: Lang; text: Dictionary }) {
  const [list, setList] = useState<AlertList | null>(null);
  const [failed, setFailed] = useState<ErrorCode | null>(null);
  const [query, setQuery] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setFailed(null);
    try {
      setList(await fetchAlerts());
    } catch (error) {
      setFailed(error instanceof SearchError ? error.code : "generic");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setFailed(null);
    try {
      await action();
    } catch (error) {
      setFailed(error instanceof SearchError ? error.code : "generic");
    } finally {
      setBusy(false);
    }
  }

  function add(event: FormEvent) {
    event.preventDefault();
    const clean = query.trim();
    if (!clean) return;
    void run(async () => {
      await createAlert(clean);
      setQuery("");
      await load();
    });
  }

  const full = list ? list.items.length >= list.max : false;

  return (
    <section aria-live="polite">
      <h1>{text.alerts.title}</h1>
      <p className="hint">{text.alerts.note}</p>
      {failed === "auth_required" && (
        <p className="notice">
          {text.alerts.login} <Link href={`/${lang}/account`}>{text.account.signIn}</Link>
        </p>
      )}
      {failed && failed !== "auth_required" && (
        <div className="notice" role="alert">
          <p>{text.errors[failed]}</p>
        </div>
      )}
      {!list && !failed && <p className="loading">{text.loading}</p>}
      {list && (
        <>
          <p className="hint">
            <bdi dir="ltr">{fill(text.alerts.count, { n: list.items.length, max: list.max })}</bdi>
          </p>

          {list.telegram === "active" && <p className="notice">{text.alerts.active}</p>}
          {list.telegram !== "active" && (
            <div className="notice">
              <p>{text.alerts.needLink}</p>
              {list.telegram === "pending" && <p>{text.alerts.pending}</p>}
              <label>
                <input
                  type="checkbox"
                  checked={agreed}
                  onChange={(event) => setAgreed(event.target.checked)}
                />{" "}
                {text.alerts.consent}
              </label>
              <button
                type="button"
                className="primary"
                disabled={busy || !agreed}
                onClick={() =>
                  void run(async () => {
                    setUrl(await linkTelegram(agreed));
                    await load();
                  })
                }
              >
                {text.alerts.connect}
              </button>
              {url && (
                <p>
                  <a href={url} target="_blank" rel="noopener noreferrer">
                    {text.alerts.open}
                  </a>
                </p>
              )}
            </div>
          )}
          {list.telegram !== "none" && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  await unlinkTelegram();
                  setUrl(null);
                  setAgreed(false);
                  await load();
                })
              }
            >
              {text.alerts.unlink}
            </button>
          )}

          <form onSubmit={add}>
            <label>
              {text.alerts.queryLabel}
              <input
                type="text"
                value={query}
                maxLength={80}
                dir="auto"
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>
            <button type="submit" className="primary" disabled={busy || full || !query.trim()}>
              {text.alerts.add}
            </button>
          </form>
          {full && <p className="hint">{text.errors.alert_limit}</p>}

          {list.items.length === 0 && <p className="notice">{text.alerts.empty}</p>}
          <ul>
            {list.items.map((item) => (
              <li key={item.id} className="offer">
                <p className="title" dir="auto">
                  {item.query}
                </p>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    void run(async () => {
                      await deleteAlert(item.id);
                      await load();
                    })
                  }
                >
                  {text.alerts.remove}
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
