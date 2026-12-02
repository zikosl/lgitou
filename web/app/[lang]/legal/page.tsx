import { notFound } from "next/navigation";

import { TermsSummary } from "../../../components/TermsSummary.tsx";
import { DICTIONARIES, isLang } from "../../../lib/i18n.ts";
import { PAYEE_NAME } from "../../../lib/payee.ts";

// Summary of the payment conditions. The full CGU is a later task.
export default async function Page({ params }: PageProps<"/[lang]/legal">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const text = DICTIONARIES[lang];
  return (
    <section>
      <h1>{text.terms.pageTitle}</h1>
      <TermsSummary text={text} payee={PAYEE_NAME} />
      <p className="hint">{text.terms.soon}</p>
    </section>
  );
}
