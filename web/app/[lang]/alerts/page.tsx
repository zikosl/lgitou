import { notFound } from "next/navigation";

import { AlertsView } from "../../../components/AlertsView.tsx";
import { DICTIONARIES, isLang } from "../../../lib/i18n.ts";

export default async function Page({ params }: PageProps<"/[lang]/alerts">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  return <AlertsView lang={lang} text={DICTIONARIES[lang]} />;
}
