import { notFound } from "next/navigation";

import { SearchApp } from "../../components/SearchApp.tsx";
import { DICTIONARIES, isLang } from "../../lib/i18n.ts";
import "../home.css";

export default async function Page({ params }: PageProps<"/[lang]">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  return <SearchApp lang={lang} text={DICTIONARIES[lang]} />;
}
