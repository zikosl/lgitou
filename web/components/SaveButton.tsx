"use client";

import { useState } from "react";

import { SearchError, forgetOffer, saveOffer, type ErrorCode } from "../lib/api.ts";
import { sendEvent } from "../lib/events.ts";
import type { Dictionary } from "../lib/i18n.ts";
import { useSignedIn } from "./useSignedIn.ts";

// Keeps the reference of an offer. Shown only to a signed-in seller.
export function SaveButton({ text, offerId }: { text: Dictionary; offerId: number }) {
  const signedIn = useSignedIn();
  const [savedId, setSavedId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<ErrorCode | null>(null);

  if (!signedIn) return null;

  async function toggle() {
    setBusy(true);
    setFailed(null);
    try {
      if (savedId === null) {
        setSavedId(await saveOffer(offerId));
        sendEvent("save_offer");
      } else {
        await forgetOffer(savedId);
        setSavedId(null);
      }
    } catch (error) {
      setFailed(error instanceof SearchError ? error.code : "generic");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className="save"
        aria-pressed={savedId !== null}
        disabled={busy}
        onClick={() => void toggle()}
      >
        {savedId === null ? text.saved.save : text.saved.saved}
      </button>
      {failed && (
        <span className="hint" role="alert">
          {text.errors[failed]}
        </span>
      )}
    </>
  );
}
