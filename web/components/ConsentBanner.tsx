"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import type { Dictionary } from "../lib/i18n.ts";
import { readConsent, writeConsent, type Choice } from "../lib/pixel.ts";
import { disablePixel, enablePixel, pixelConfigured, track } from "../lib/track.ts";

// Asks before the Meta Pixel is loaded. Nothing at all without a Pixel ID.
// "Refuse" is as big and as easy to reach as "Accept", and the choice can be
// changed later from the footer.
export function ConsentBanner({ text }: { text: Dictionary }) {
  const [choice, setChoice] = useState<Choice | null>(null);
  const [ready, setReady] = useState(false);
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const lastPage = useRef<string | null>(null);

  useEffect(() => {
    if (!pixelConfigured) return;
    const stored = readConsent(window.localStorage);
    setChoice(stored);
    setReady(true);
    if (stored === "granted") enablePixel();
  }, []);

  // One PageView per page, only while the consent is given.
  useEffect(() => {
    if (choice !== "granted" || lastPage.current === pathname) return;
    lastPage.current = pathname;
    track("PageView");
  }, [choice, pathname]);

  if (!pixelConfigured || !ready) return null;

  function decide(next: Choice) {
    writeConsent(window.localStorage, next);
    if (next === "granted") enablePixel();
    else disablePixel();
    setChoice(next);
    setOpen(false);
  }

  const asking = choice === null || open;
  return (
    <>
      {asking && (
        <div className="consent" role="dialog" aria-label={text.consent.title}>
          <p>{text.consent.text}</p>
          <div className="actions">
            <button type="button" className="consent-button" onClick={() => decide("granted")}>
              {text.consent.accept}
            </button>
            <button type="button" className="consent-button" onClick={() => decide("denied")}>
              {text.consent.refuse}
            </button>
          </div>
        </div>
      )}
      {choice !== null && !open && (
        <button type="button" className="consent-settings" onClick={() => setOpen(true)}>
          {text.consent.settings}
        </button>
      )}
    </>
  );
}
