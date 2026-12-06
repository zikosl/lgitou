"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { fetchPlans } from "../lib/api.ts";
import { sendEvent } from "../lib/events.ts";
import { amount, fill } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import { PAYEE_NAME } from "../lib/payee.ts";
import { planLines, startChoice } from "../lib/pricing.ts";
import { track } from "../lib/track.ts";
import type { PlanCode, PriceList } from "../lib/types.ts";
import { TermsSummary } from "./TermsSummary.tsx";
import { useMe } from "./useMe.ts";

// The price page. Every number comes from the API; the payment is finished by
// hand, on WhatsApp.
export function PricingView({ lang, text }: { lang: Lang; text: Dictionary }) {
  const { me } = useMe();
  const [list, setList] = useState<PriceList | null>(null);
  const [failed, setFailed] = useState(false);
  const [days, setDays] = useState(30);
  const [plan, setPlan] = useState<PlanCode | null>(null);
  const [agreed, setAgreed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setFailed(false);
    fetchPlans()
      .then((found) => {
        if (!alive) return;
        // A link (from a limit wall) may carry the choice.
        const asked = startChoice(window.location.search, found.preselected);
        setList(found);
        setDays(asked.days);
        setPlan(asked.plan);
        sendEvent("plan_view", { plan: found.current ?? "free" });
      })
      .catch(() => alive && setFailed(true));
    return () => {
      alive = false;
    };
  }, [attempt]);

  if (failed) {
    return (
      <div className="notice" role="alert">
        <p>{text.pricing.failed}</p>
        <button type="button" className="primary" onClick={() => setAttempt(attempt + 1)}>
          {text.retry}
        </button>
      </div>
    );
  }
  if (!list) return <p className="hint">{text.loading}</p>;

  const unit = lang === "ar" ? "دج" : "DA";
  const money = (value: number) => `${amount(value)} ${unit}`;
  const free = list.plans.find((item) => item.code === "free");
  const selected = list.plans.find((item) => item.code === plan && item.code !== "free");
  const price = selected?.prices[String(days)];
  const email = me?.user?.email;
  const message =
    selected && price !== undefined && email
      ? fill(text.plan.whatsappText, {
          plan: text.plan.names[selected.code],
          days,
          price: money(price),
          payee: PAYEE_NAME,
          email,
        })
      : null;

  return (
    <div className="pricing">
      <p>{text.pricing.intro}</p>
      <p className="hint">{text.pricing.contactFree}</p>
      {list.founding.open && (
        <p className="hint founding">
          {fill(text.pricing.founding, {
            limit: list.founding.limit,
            until: list.founding.until,
            taken: list.founding.taken,
          })}
        </p>
      )}
      <fieldset className="durations">
        <legend>{text.plan.days}</legend>
        {[30, 90].map((value) => (
          <label key={value}>
            <input
              type="radio"
              name="duration"
              checked={days === value}
              onChange={() => setDays(value)}
            />{" "}
            {value === 30 ? text.pricing.for30 : text.pricing.for90}
          </label>
        ))}
      </fieldset>

      {list.plans.map((item) => {
        const name = text.plan.names[item.code];
        return (
          <section
            key={item.code}
            className={`plan-card${item.code === plan ? " chosen" : ""}`}
            aria-label={name}
          >
            <h2>
              <bdi>{name}</bdi>
              {item.code === "pro" && <span className="badge">{text.pricing.recommended}</span>}
            </h2>
            {item.code === list.current && <p className="hint">{text.pricing.yourPlan}</p>}
            {item.code === "free" ? (
              <p className="price">{text.pricing.free}</p>
            ) : (
              <>
                {[30, 90].map((value) => {
                  const cost = item.prices[String(value)];
                  if (cost === undefined) return null;
                  return (
                    <p key={value} className={value === days ? "price" : "hint"}>
                      <bdi>{money(cost)}</bdi> / {value === 30 ? text.pricing.for30 : text.pricing.for90}
                      {value === 90 && (
                        <>
                          {" "}
                          ({fill(text.pricing.perMonth, { price: money(Math.round(cost / 3)) })})
                        </>
                      )}
                    </p>
                  );
                })}
                {item.locked && <p className="hint">{text.pricing.yourPrice}</p>}
              </>
            )}
            <ul>
              {planLines(text, item).map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
            {item.code === "free" ? (
              !list.current && (
                <Link className="primary" href={`/${lang}/account`}>
                  {text.pricing.startFree}
                </Link>
              )
            ) : (
              <button
                type="button"
                className="primary"
                aria-pressed={item.code === plan}
                onClick={() => {
                  setPlan(item.code);
                  setAgreed(false);
                }}
              >
                {fill(item.code === plan ? text.pricing.chosen : text.pricing.choose, { plan: name })}
              </button>
            )}
          </section>
        );
      })}

      {selected && price !== undefined && (
        <div className="upgrade" id="pay">
          <h2>
            <bdi>{text.plan.names[selected.code]}</bdi> · {days === 30 ? text.pricing.for30 : text.pricing.for90} ·{" "}
            <bdi>{money(price)}</bdi>
          </h2>
          <TermsSummary
            text={text}
            payee={PAYEE_NAME}
            whatsapp={list.whatsapp && PAYEE_NAME ? list.whatsapp : null}
          />
          {!list.whatsapp ? (
            <p className="hint">{text.plan.closed}</p>
          ) : !PAYEE_NAME ? (
            <p className="hint">{text.terms.closedPayee}</p>
          ) : !message ? (
            <Link className="primary" href={`/${lang}/account`}>
              {text.pricing.signIn}
            </Link>
          ) : (
            <>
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
                  href={`https://wa.me/${list.whatsapp}?text=${encodeURIComponent(message)}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={() => {
                    sendEvent("upgrade_whatsapp_click", { target: selected.code, days });
                    track("InitiateCheckout", { value: price });
                  }}
                >
                  {text.plan.whatsapp} <bdi>({money(price)})</bdi>
                </a>
              ) : (
                <button type="button" className="primary contact whatsapp" disabled>
                  {text.plan.whatsapp}
                </button>
              )}
            </>
          )}
        </div>
      )}

      <h2>{text.pricing.rules}</h2>
      <ul>
        {free && free.trial_days > 0 && <li>{fill(text.pricing.trial, { n: free.trial_days })}</li>}
        <li>{text.pricing.reset}</li>
        <li>{text.pricing.final}</li>
        <li>{text.pricing.starts}</li>
        <li>{text.terms.refund}</li>
      </ul>
      <h2>{text.pricing.soonTitle}</h2>
      <ul>
        {text.pricing.soon.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <p>
        <Link href={`/${lang}/legal`}>{text.terms.full}</Link>
      </p>
    </div>
  );
}
