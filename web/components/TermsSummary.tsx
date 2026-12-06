import type { ReactNode } from "react";

import { fill } from "../lib/format.ts";
import type { Dictionary } from "../lib/i18n.ts";
import { CCP_NUMBER, RIP_NUMBER } from "../lib/payee.ts";
import { CopyButton } from "./CopyButton.tsx";

// The conditions of a payment, in plain words. Also the page /legal.
// An account number is shown only beside its owner and the WhatsApp number that
// takes the receipt: nobody pays without a way to be activated.
export function TermsSummary({
  text,
  payee,
  whatsapp,
  children,
}: {
  text: Dictionary;
  payee: string;
  whatsapp?: string | null;
  children?: ReactNode;
}) {
  const accounts =
    payee && whatsapp
      ? [
          { label: text.terms.ccp, value: CCP_NUMBER },
          { label: text.terms.rip, value: RIP_NUMBER },
        ].filter((account) => account.value)
      : [];
  return (
    <div className="terms">
      <h3>{text.terms.title}</h3>
      <ul>
        <li>{accounts.length > 0 ? text.terms.payShown : text.terms.pay}</li>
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
      {accounts.length > 0 && (
        <dl className="accounts">
          {accounts.map((account) => (
            <div key={account.label}>
              <dt>{account.label}</dt>
              <dd>
                <bdi dir="ltr">{account.value}</bdi>
                <CopyButton value={account.value} label={text.copy} done={text.copied} />
              </dd>
            </div>
          ))}
        </dl>
      )}
      {children}
    </div>
  );
}
