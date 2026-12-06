"use client";

import { useEffect, useState } from "react";

import { fetchPlans } from "../lib/api.ts";
import type { Dictionary } from "../lib/i18n.ts";
import { PAYEE_NAME } from "../lib/payee.ts";
import { TermsSummary } from "./TermsSummary.tsx";

// The summary of /legal, with the same WhatsApp number as the payment panel.
// Without an answer of the API the line is left out: no number is ever guessed.
export function LegalTerms({ text }: { text: Dictionary }) {
  const [whatsapp, setWhatsapp] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    fetchPlans()
      .then((found) => alive && setWhatsapp(found.whatsapp))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  return <TermsSummary text={text} payee={PAYEE_NAME} whatsapp={PAYEE_NAME ? whatsapp : null} />;
}
