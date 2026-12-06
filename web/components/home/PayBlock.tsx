import Link from "next/link";

import type { HomeText } from "../../lib/home-text.ts";
import type { Lang } from "../../lib/i18n.ts";

export function Ticker({ home }: { home: HomeText }) {
  const words = [...home.products, ...home.words];
  // Twice the list, so that the loop has no hole. Decoration only.
  const row = (list: string[]) => (
    <div className="ticker-row">
      {[...list, ...list].map((word, index) => (
        <span key={index}>{word}</span>
      ))}
    </div>
  );
  return (
    <div className="ticker" aria-hidden="true">
      {row(words)}
      {row([...words].reverse())}
    </div>
  );
}

export function PayBlock({ lang, home }: { lang: Lang; home: HomeText }) {
  const text = home.pay;
  return (
    <section className="pay-block">
      <div className="ghost" aria-hidden="true">
        LGUITOU
      </div>
      <div className="wrap">
        <h2>{text.title}</h2>
        <p>{text.intro}</p>
        <dl className="pay-facts">
          <div>
            <dt>{text.method}</dt>
            <dd>
              <bdi>{text.methodValue}</bdi>
            </dd>
          </div>
          <div>
            <dt>{text.activation}</dt>
            <dd>{text.activationValue}</dd>
          </div>
          <div>
            <dt>{text.hours}</dt>
            <dd>{text.hoursValue}</dd>
          </div>
        </dl>
        <p className="pay-max">{text.max}</p>
        <p className="pay-links">
          <Link className="sign dark" href={`/${lang}/account`}>
            {text.account}
          </Link>
          <Link className="sign" href={`/${lang}/pricing`}>
            {text.plans}
          </Link>
        </p>
      </div>
    </section>
  );
}
