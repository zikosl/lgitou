import { notFound } from "next/navigation";

import { LegalTerms } from "../../../components/LegalTerms.tsx";
import { DICTIONARIES, isLang } from "../../../lib/i18n.ts";

// Summary of the payment conditions. The full CGU is a later task.
export default async function Page({ params }: PageProps<"/[lang]/legal">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const text = DICTIONARIES[lang];
  return (
    <section>
      <h1>{text.terms.pageTitle}</h1>
      <LegalTerms text={text} />
      <p className="hint">{text.terms.soon}</p>
    </section>
  );
}
