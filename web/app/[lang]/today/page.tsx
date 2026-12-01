import { notFound } from "next/navigation";

import { TodayList } from "../../../components/TodayList.tsx";
import { DICTIONARIES, isLang } from "../../../lib/i18n.ts";

export default async function Page({ params }: PageProps<"/[lang]/today">) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  return <TodayList lang={lang} text={DICTIONARIES[lang]} />;
}
