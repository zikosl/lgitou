"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { fetchFounding, fetchUpgrade } from "../lib/api.ts";
import { sendEvent } from "../lib/events.ts";
import { amount, fill } from "../lib/format.ts";
import { PAYEE_NAME } from "../lib/payee.ts";
import { gains } from "../lib/perks.ts";
import { track } from "../lib/track.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Founding, Upgrade } from "../lib/types.ts";
import { TermsSummary } from "./TermsSummary.tsx";

// The plan above the current one, and the WhatsApp message that asks for it.
// Nothing is bought here: the payment is finished by hand, on WhatsApp.
export function UpgradePanel({
  lang,
  text,
  email,
}: {
  lang: Lang;
  text: Dictionary;
  email: string | null;
}) {
  const [upgrade, setUpgrade] = useState<Upgrade | null>(null);
  const [days, setDays] = useState<number | null>(null);
  // The WhatsApp link opens only after the terms were read.
  const [agreed, setAgreed] = useState(false);

  const [founding, setFounding] = useState<Founding | null>(null);

  useEffect(() => {
    let alive = true;
    // A failed call just hides the line: no number is ever guessed.
    fetchFounding()
      .then((found) => alive && setFounding(found))
      .catch(() => {});
    fetchUpgrade()
      .then((found) => {
        if (!alive) return;
        setUpgrade(found);
        setDays(found.preselected);
        sendEvent("upgrade_panel_open", { plan: found.current });
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  if (!upgrade) return null;
  const { next } = upgrade;
  if (!next) return <p className="hint">{text.plan.top}</p>;

  const chosen = days ?? upgrade.preselected;
  const planName = text.plan.names[next.code];
  const unit = lang === "ar" ? "دج" : "DA";
  const price = next.prices[String(chosen)];
  const message = fill(text.plan.whatsappText, {
    plan: planName,
    days: chosen,
    price: price !== undefined ? `${amount(price)} ${unit}` : "",
    payee: PAYEE_NAME,
    email: email ?? "",
  });
  const lines = gains(text, upgrade.current, next.code);

  return (
    <div className="upgrade" id="plans">
      <h2>
        {text.plan.upgrade}: <bdi>{planName}</bdi>
      </h2>
      <p>
        {text.plan.photo}: <bdi dir="ltr">{next.photo_week}</bdi> / {text.plan.week},{" "}
        <bdi dir="ltr">{next.photo_month}</bdi> / {text.plan.month}
      </p>
      <p>
        {text.plan.name}: <bdi dir="ltr">{next.name_week}</bdi> / {text.plan.week},{" "}
        <bdi dir="ltr">{next.name_month}</bdi> / {text.plan.month}
      </p>
      {lines.length > 0 && (
        <>
          <h3>{text.plan.gainTitle}</h3>
          <ul className="gains">
            {lines.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </>
      )}
      {founding?.open && (
        <p className="hint founding">
          {fill(text.plan.founding, {
            until: founding.until,
            limit: founding.limit,
            taken: founding.taken,
          })}
        </p>
      )}
      <fieldset>
        <legend>{text.plan.days}</legend>
        {[30, 90].map((value) => (
          <label key={value}>
            <input
              type="radio"
              name="days"
              checked={chosen === value}
              onChange={() => setDays(value)}
            />{" "}
            {value === 30 ? text.plan.d30 : text.plan.d90}
            {next.prices[String(value)] !== undefined && (
              <>
                {" "}
                <bdi>
                  {amount(next.prices[String(value)])} {unit}
                </bdi>
              </>
            )}
          </label>
        ))}
      </fieldset>
      {upgrade.whatsapp && PAYEE_NAME && price !== undefined ? (
        <>
          <TermsSummary text={text} payee={PAYEE_NAME} whatsapp={upgrade.whatsapp} />
          <label className="agree">
            <input
              type="checkbox"
              checked={agreed}
              onChange={(event) => setAgreed(event.target.checked)}
            />{" "}
            {text.terms.agree}{" "}
            <Link href={`/${lang}/legal`} target="_blank">
              ({text.terms.full})
            </Link>
          </label>
          {agreed ? (
            <a
              className="primary contact whatsapp"
              href={`https://wa.me/${upgrade.whatsapp}?text=${encodeURIComponent(message)}`}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => {
                sendEvent("upgrade_whatsapp_click", { target: next.code, days: chosen });
                track("InitiateCheckout", { value: price });
              }}
            >
              {text.plan.whatsapp}
              {price !== undefined && (
                <>
                  {" "}
                  <bdi>
                    ({amount(price)} {unit})
                  </bdi>
                </>
              )}
            </a>
          ) : (
            <button type="button" className="primary contact whatsapp" disabled>
              {text.plan.whatsapp}
            </button>
          )}
        </>
      ) : (
        <>
          <TermsSummary text={text} payee={PAYEE_NAME} />
          {/* No price means no message: nobody is asked to pay "?". */}
          <p className="hint">
            {upgrade.whatsapp && !PAYEE_NAME ? text.terms.closedPayee : text.plan.closed}
          </p>
        </>
      )}
    </div>
  );
}
