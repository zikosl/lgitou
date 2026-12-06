import { notFound } from "next/navigation";

import { PricingView } from "../../../components/PricingView.tsx";
import { DICTIONARIES, isLang } from "../../../lib/i18n.ts";

export default async function Page({ params }: PageProps<"/[lang]/pricing">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const text = DICTIONARIES[lang];
  return (
    <section>
      <h1>{text.pricing.title}</h1>
      <PricingView lang={lang} text={text} />
    </section>
  );
}
