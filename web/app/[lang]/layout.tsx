import "@fontsource/dm-mono/500.css";
import "@fontsource/lalezar/400.css";
import "@fontsource/readex-pro/400.css";
import "@fontsource/readex-pro/600.css";
import "@fontsource/readex-pro/700.css";
import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { ConsentBanner } from "../../components/ConsentBanner.tsx";
import { FooterOwner } from "../../components/FooterOwner.tsx";
import { DICTIONARIES, LANGS, direction, isLang } from "../../lib/i18n.ts";
import "../globals.css";

export const dynamicParams = false;

export function generateStaticParams() {
  return LANGS.map((lang) => ({ lang }));
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#1B26D9",
};

export async function generateMetadata({
  params,
}: LayoutProps<"/[lang]">): Promise<Metadata> {
  const { lang } = await params;
  const text = DICTIONARIES[isLang(lang) ? lang : "ar"];
  return {
    title: "لقيتو · Lguitou",
    description: text.subtitle,
    // Not public yet (docs/decisions/0005): keep it out of search engines.
    robots: { index: false, follow: false },
  };
}

const NAMES = { ar: "عربية", fr: "Français", en: "English" } as const;

export default async function Layout({
  children,
  params,
}: LayoutProps<"/[lang]"> & { children: ReactNode }) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const text = DICTIONARIES[lang];

  return (
    <html lang={lang === "ar" ? "ar-DZ" : lang} dir={direction(lang)}>
      <body>
        <header className="top">
          <div className="top-inner">
            <Link href={`/${lang}`} className="brand">
              {text.brand}
            </Link>
            <nav className="languages">
              <Link href={`/${lang}/pricing`} className="account-link">
                {text.pricing.link}
              </Link>
              <Link href={`/${lang}/account`} className="account-link">
                {text.account.title}
              </Link>
              {LANGS.filter((other) => other !== lang).map((other) => (
                // A full page load: the <html> direction changes with the language.
                <a key={other} href={`/${other}`} lang={other} hrefLang={other}>
                  {NAMES[other]}
                </a>
              ))}
            </nav>
          </div>
        </header>
        <main>{children}</main>
        <footer className="disclaimer">
          <p>{text.disclaimer}</p>
          <FooterOwner text={text} />
          <ConsentBanner text={text} />
        </footer>
      </body>
    </html>
  );
}
