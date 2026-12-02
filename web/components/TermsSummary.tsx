import { fill } from "../lib/format.ts";
import type { Dictionary } from "../lib/i18n.ts";

// The conditions of a payment, in plain words. Also the page /legal.
export function TermsSummary({
  text,
  payee,
  whatsapp,
}: {
  text: Dictionary;
  payee: string;
  whatsapp?: string | null;
}) {
  return (
    <div className="terms">
      <h3>{text.terms.title}</h3>
      <ul>
        <li>{text.terms.pay}</li>
        {whatsapp && (
          <li>
            {fill(text.terms.number, { number: "⁦+" + whatsapp + "⁩" })}
          </li>
        )}
        {payee && (
          <li>
            {fill(text.terms.payee, { name: "⁨" + payee + "⁩" })}
          </li>
        )}
        <li>{text.terms.activate}</li>
        <li>{text.terms.refund}</li>
      </ul>
    </div>
  );
}
