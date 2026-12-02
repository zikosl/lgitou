"use client";

import { useEffect, useState } from "react";

import { fetchUpgrade } from "../lib/api.ts";
import { sendEvent } from "../lib/events.ts";
import { amount, fill } from "../lib/format.ts";
import { track } from "../lib/track.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Upgrade } from "../lib/types.ts";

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

  useEffect(() => {
    let alive = true;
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
  const message = fill(text.plan.whatsappText, {
    plan: planName,
    days: chosen,
    email: email ?? "",
  });
  const unit = lang === "ar" ? "دج" : "DA";
  const price = next.prices[String(chosen)];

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
      {upgrade.whatsapp ? (
        <>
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
          <p className="hint">{text.plan.manual}</p>
        </>
      ) : (
        <p className="hint">{text.plan.closed}</p>
      )}
    </div>
  );
}
