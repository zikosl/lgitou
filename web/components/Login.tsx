"use client";

import { useState, type FormEvent } from "react";

import { SearchError, requestCode, verifyCode, type ErrorCode } from "../lib/api.ts";
import type { Dictionary } from "../lib/i18n.ts";
import type { Login as LoggedIn } from "../lib/types.ts";

// E-mail, then the code received. No password.
export function Login({
  text,
  title,
  onDone,
}: {
  text: Dictionary;
  title: string;
  onDone: (login: LoggedIn) => void;
}) {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"email" | "code">("email");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<ErrorCode | null>(null);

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

  const send = () =>
    run(async () => {
      await requestCode(email.trim());
      setCode("");
      setStep("code");
    });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    if (step === "email") void send();
    else void run(async () => onDone(await verifyCode(email.trim(), code)));
  }

  return (
    <form className="login" onSubmit={submit} noValidate>
      <h2>{title}</h2>
      <p>{text.login.free}</p>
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
          {text.errors[failed]}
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
          <button type="button" disabled={busy} onClick={() => void send()}>
            {text.login.resend}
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
