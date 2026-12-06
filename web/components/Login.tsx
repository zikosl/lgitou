"use client";

import { useEffect, useState, type FormEvent } from "react";

import { SearchError, requestCode, verifyCode, type ErrorCode } from "../lib/api.ts";
import { fill, moment } from "../lib/format.ts";
import { track } from "../lib/track.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Login as LoggedIn } from "../lib/types.ts";

const RESEND_SECONDS = 30;

// E-mail, then the code received. No password.
export function Login({
  lang,
  text,
  title,
  stay = false,
  onDone,
}: {
  lang: Lang;
  text: Dictionary;
  title: string;
  // Opened in the middle of a search: the photo or words live in this page only.
  stay?: boolean;
  onDone: (login: LoggedIn) => void;
}) {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"email" | "code">("email");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<{ code: ErrorCode; until: string } | null>(null);

  // Seconds before the code can be asked again (the server limits it too).
  const [wait, setWait] = useState(0);
  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setFailed(null);
    try {
      await action();
    } catch (error) {
      const known = error instanceof SearchError ? error : null;
      const until = known?.detail.available_at;
      setFailed({
        code: known?.code ?? "generic",
        until: typeof until === "string" ? moment(lang, until) : "",
      });
    } finally {
      setBusy(false);
    }
  }

  const send = () =>
    run(async () => {
      await requestCode(email.trim());
      setCode("");
      setStep("code");
      setWait(RESEND_SECONDS);
    });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    if (step === "email") void send();
    else {
      void run(async () => {
        const login = await verifyCode(email.trim(), code);
        // Only after the code was right, and only for a new account.
        if (login.new_account) track("CompleteRegistration");
        onDone(login);
      });
    }
  }

  return (
    <form className="login" onSubmit={submit} noValidate>
      <h2>{title}</h2>
      <p>{text.login.free}</p>
      <p>{text.login.trial}</p>
      {stay && <p className="hint">{text.login.stay}</p>}
      {step === "email" ? (
        <label>
          {text.login.email}
          <input
            key="email"
            type="email"
            dir="ltr"
            autoComplete="email"
            value={email}
            maxLength={254}
            required
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
      ) : (
        <>
          <p>
            {text.login.sentTo} <bdi dir="ltr">{email.trim()}</bdi>
          </p>
          <p className="hint">{text.login.codeHint}</p>
          <label>
            {text.login.code}
            <input
              key="code"
              type="text"
              dir="ltr"
              inputMode="numeric"
              autoComplete="one-time-code"
              autoFocus
              value={code}
              // Digits only, also when they are pasted with spaces: no maxLength,
              // which would cut the text before the spaces are removed.
              onChange={(event) =>
                setCode(event.target.value.replace(/\D/g, "").slice(0, 6))
              }
            />
          </label>
        </>
      )}
      {failed && (
        <p className="notice old" role="alert">
          {text.errors[failed.code]}
          {failed.until && (
            <>
              {" "}
              {text.login.retryFrom} <bdi>{failed.until}</bdi>.
            </>
          )}
        </p>
      )}
      <button
        type="submit"
        className="primary"
        disabled={busy || (step === "email" ? !email.trim() : code.length !== 6)}
      >
        {step === "email" ? text.login.send : text.login.verify}
      </button>
      {step === "code" && (
        <div className="actions">
          <button type="button" disabled={busy || wait > 0} onClick={() => void send()}>
            {wait > 0 ? fill(text.login.resendIn, { s: wait }) : text.login.resend}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setFailed(null);
              setStep("email");
            }}
          >
            {text.login.change}
          </button>
        </div>
      )}
    </form>
  );
}
