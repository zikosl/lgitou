import type { Lang } from "./i18n.ts";
import type { Offer } from "./types.ts";

// Latin digits in every language: that is how Algerian sellers write prices.
// The groups are tied by a no-break space: with a plain space, right-to-left
// text shows "12 000" as "000 12".
export function amount(value: number): string {
  const [whole, decimals] = value.toFixed(2).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0");
  return decimals === "00" ? grouped : `${grouped},${decimals}`;
}

export function price(lang: Lang, value: number): string {
  return `${amount(value)} ${lang === "ar" ? "دج" : "DA"}`;
}

const UNITS: Record<Lang, Partial<Record<NonNullable<Offer["price_unit"]>, string>>> = {
  ar: {
    piece: "للحبة",
    dozen: "للدزينة",
    carton: "للكرطونة",
    pack: "للباكي",
    kg: "للكيلو",
    meter: "للمترو",
  },
  fr: {
    piece: "la pièce",
    dozen: "la douzaine",
    carton: "le carton",
    pack: "le paquet",
    kg: "le kilo",
    meter: "le mètre",
  },
  en: {
    piece: "per piece",
    dozen: "per dozen",
    carton: "per carton",
    pack: "per pack",
    kg: "per kilo",
    meter: "per metre",
  },
};

export function pieces(lang: Lang, count: number): string {
  if (lang === "fr") return `${count} pièces`;
  if (lang === "en") return `${count} pieces`;
  return count >= 3 && count <= 10 ? `${count} حبات` : `${count} حبة`;
}

// "للكرطونة (24 حبة)". Empty when the post gives no unit.
export function unit(lang: Lang, offer: Offer): string {
  const name = offer.price_unit ? (UNITS[lang][offer.price_unit] ?? "") : "";
  if (!name || offer.price_unit === "piece" || !offer.units_per_price) return name;
  return `${name} (${pieces(lang, offer.units_per_price)})`;
}

// The price of one piece, shown only when it differs from the posted price.
export function perPiece(lang: Lang, offer: Offer): string | null {
  const value = offer.piece_price_dzd;
  if (value === null || offer.price_unit === "piece") return null;
  if (lang === "ar") return `يعني ${price(lang, value)} للحبة`;
  if (lang === "fr") return `soit ${price(lang, value)} la pièce`;
  return `that is ${price(lang, value)} per piece`;
}

export function age(lang: Lang, days: number): string {
  if (lang === "fr") {
    if (days === 0) return "aujourd'hui";
    return days === 1 ? "hier" : `il y a ${days} jours`;
  }
  if (lang === "en") {
    if (days === 0) return "today";
    return days === 1 ? "yesterday" : `${days} days ago`;
  }
  if (days === 0) return "اليوم";
  if (days === 1) return "البارح";
  if (days === 2) return "قبل يومين";
  return days <= 10 ? `قبل ${days} أيام` : `قبل ${days} يوم`;
}

export function oldOffer(lang: Lang, days: number): string {
  if (lang === "fr") return `Offre ancienne (${age(lang, days)}), confirme avant de payer`;
  if (lang === "en") return `Old offer (${age(lang, days)}), check before you pay`;
  return `عرض قديم (${age(lang, days)})، تأكد مع الجملاجي قبل ما تخلص`;
}

export function foundAt(lang: Lang, sellers: number): string {
  if (lang === "fr") {
    return sellers === 1 ? "Trouvé chez un grossiste" : `Trouvé chez ${sellers} grossistes`;
  }
  if (lang === "en") {
    return sellers === 1 ? "Found at one wholesaler" : `Found at ${sellers} wholesalers`;
  }
  if (sellers === 1) return "لقيناه عند جملاجي واحد";
  if (sellers === 2) return "لقيناه عند زوج جملاجية";
  return sellers <= 10 ? `لقيناه عند ${sellers} جملاجية` : `لقيناه عند ${sellers} جملاجي`;
}

export function showAll(lang: Lang, count: number): string {
  if (lang === "fr") return `Voir toutes les offres (${count})`;
  if (lang === "en") return `See all offers (${count})`;
  return `شوف العروض الكل (${count})`;
}
