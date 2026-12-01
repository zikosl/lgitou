import { notFound } from "next/navigation";

import { AccountView } from "../../../components/AccountView.tsx";
import { DICTIONARIES, isLang } from "../../../lib/i18n.ts";

export default async function Page({ params }: PageProps<"/[lang]/account">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  return <AccountView lang={lang} text={DICTIONARIES[lang]} />;
}
