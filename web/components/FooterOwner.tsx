"use client";

import { useEffect, useState } from "react";

import { fetchPlans } from "../lib/api.ts";
import { fill } from "../lib/format.ts";
import type { Dictionary } from "../lib/i18n.ts";
import { PAYEE_NAME } from "../lib/payee.ts";

// Who runs the site and how to reach them, on every page. The WhatsApp number is
// the one of the payment panel: without an answer of the API it is left out.
export function FooterOwner({ text }: { text: Dictionary }) {
  const [whatsapp, setWhatsapp] = useState<string | null>(null);

  useEffect(() => {
    if (!PAYEE_NAME) return;
    let alive = true;
    fetchPlans()
      .then((found) => alive && setWhatsapp(found.whatsapp))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  if (!PAYEE_NAME) return null;
  return (
    <p className="owner">
      {fill(text.owner, { name: "⁨" + PAYEE_NAME + "⁩" })}
      {whatsapp && (
        <a href={`https://wa.me/${whatsapp}`} rel="noreferrer">
          WhatsApp <bdi dir="ltr">+{whatsapp}</bdi>
        </a>
      )}
    </p>
  );
}
