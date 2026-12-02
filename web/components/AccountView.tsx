"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  SearchError,
  deleteAccount,
  fetchMe,
  logout,
  type ErrorCode,
} from "../lib/api.ts";
import { moment } from "../lib/format.ts";
import { devicesLine } from "../lib/perks.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Me } from "../lib/types.ts";
import { Login } from "./Login.tsx";
import { UpgradePanel } from "./UpgradePanel.tsx";
import { UsageMeter } from "./UsageMeter.tsx";

export function AccountView({ lang, text }: { lang: Lang; text: Dictionary }) {
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState<ErrorCode | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);

  const run = useCallback(async (action: () => Promise<void>) => {
    setBusy(true);
    setFailed(null);
    try {
      await action();
    } catch (error) {
      setFailed(error instanceof SearchError ? error.code : "generic");
    } finally {
      setBusy(false);
    }
  }, []);

  const load = useCallback(() => run(async () => setMe(await fetchMe())), [run]);

  useEffect(() => {
    void load();
  }, [load]);

  const leave = (action: () => Promise<void>) =>
    run(async () => {
      await action();
      setConfirming(false);
      setMe({ accounts: true, user: null });
    });

  return (
    <section>
      <h1>{text.account.title}</h1>
      {failed && (
        <div className="notice" role="alert">
          <p>{text.errors[failed]}</p>
          {!me && (
            <button type="button" className="primary" onClick={() => void load()}>
              {text.retry}
            </button>
          )}
        </div>
      )}
      {!me && !failed && <p className="loading">{text.account.loading}</p>}
      {me && !me.accounts && <p className="notice">{text.account.off}</p>}
      {me?.accounts && !me.user && (
        <Login
          lang={lang}
          text={text}
          title={text.account.signIn}
          onDone={() => void load()}
        />
      )}
      {me?.user && (
        <>
          <p>
            {text.account.signedAs} <bdi dir="ltr">{me.user.email}</bdi>
          </p>
          {me.plan && (
            <section className="plan">
              <h2>{text.plan.title}</h2>
              <p>
                <strong>{text.plan.names[me.plan.code]}</strong>
                {me.plan.trial_until && (
                  <>
                    {" · "}
                    {text.plan.trial} {text.plan.until} <bdi>{moment(lang, me.plan.trial_until)}</bdi>
                  </>
                )}
                {me.plan.ends_at && (
                  <>
                    {" · "}
                    {text.plan.until} <bdi>{moment(lang, me.plan.ends_at)}</bdi>
                  </>
                )}
              </p>
              <p className="hint">{devicesLine(text, me.plan.code)}</p>
              <UsageMeter lang={lang} text={text} label={text.plan.photo} usage={me.plan.photo} />
              <UsageMeter lang={lang} text={text} label={text.plan.name} usage={me.plan.name} />
              <UpgradePanel lang={lang} text={text} email={me.user.email} />
            </section>
          )}
          <p>
            <Link href={`/${lang}/saved`}>{text.saved.link}</Link>
          </p>
          <p>
            <Link href={`/${lang}/alerts`}>{text.alerts.link}</Link>
          </p>
          <button type="button" disabled={busy} onClick={() => void leave(logout)}>
            {text.account.logout}
          </button>
          <div className="danger">
            {confirming ? (
              <>
                <p>{text.account.deleteWarning}</p>
                <div className="actions">
                  <button
                    type="button"
                    className="delete"
                    disabled={busy}
                    onClick={() => void leave(deleteAccount)}
                  >
                    {text.account.deleteConfirm}
                  </button>
                  <button type="button" onClick={() => setConfirming(false)}>
                    {text.report.cancel}
                  </button>
                </div>
              </>
            ) : (
              <button type="button" onClick={() => setConfirming(true)}>
                {text.account.delete}
              </button>
            )}
          </div>
        </>
      )}
    </section>
  );
}
