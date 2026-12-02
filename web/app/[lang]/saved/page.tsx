import { notFound } from "next/navigation";

import { SavedView } from "../../../components/SavedView.tsx";
import { DICTIONARIES, isLang } from "../../../lib/i18n.ts";

export default async function Page({ params }: PageProps<"/[lang]/saved">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  return <SavedView lang={lang} text={DICTIONARIES[lang]} />;
}
