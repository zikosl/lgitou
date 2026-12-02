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

// One and many of what a minimum quantity counts.
const COUNTED: Record<Lang, Partial<Record<NonNullable<Offer["price_unit"]>, [string, string]>>> = {
  ar: {
    piece: ["حبة", "حبات"],
    dozen: ["دزينة", "دزينات"],
    carton: ["كرطونة", "كرطونات"],
    pack: ["باكي", "باكيات"],
    kg: ["كيلو", "كيلو"],
    meter: ["مترو", "مترو"],
  },
  fr: {
    piece: ["pièce", "pièces"],
    dozen: ["douzaine", "douzaines"],
    carton: ["carton", "cartons"],
    pack: ["paquet", "paquets"],
    kg: ["kg", "kg"],
    meter: ["mètre", "mètres"],
  },
  en: {
    piece: ["piece", "pieces"],
    dozen: ["dozen", "dozens"],
    carton: ["carton", "cartons"],
    pack: ["pack", "packs"],
    kg: ["kg", "kg"],
    meter: ["metre", "metres"],
  },
};

// "100 حبة", "5 كرطونات". Null when the post does not say what is counted.
export function minimum(lang: Lang, offer: Offer): string | null {
  const names = offer.min_qty_unit ? COUNTED[lang][offer.min_qty_unit] : undefined;
  const count = offer.min_qty;
  if (!names || count === null) return null;
  // Arabic takes the plural from 3 to 10 only.
  const many = lang === "ar" ? count >= 3 && count <= 10 : count > 1;
  return `${count} ${names[many ? 1 : 0]}`;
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

// Month names as written in Algeria, not the ones of the Middle East.
const MONTHS: Record<Lang, string[]> = {
  ar: [
    "جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان",
    "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
  ],
  fr: [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
  ],
  en: [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
  ],
};

// "1 ديسمبر" from "2026-12-01". Written by hand: no time zone can move the day.
export function day(lang: Lang, iso: string): string {
  const [, month, number] = iso.split("-").map(Number);
  const name = MONTHS[lang][month - 1];
  if (!name || !number) return iso;
  return `${number} ${name}`;
}

// The clock of Algiers, whatever the phone is set to.
const ALGIERS = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Africa/Algiers",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function algiers(iso: string) {
  const instant = new Date(iso);
  if (Number.isNaN(instant.getTime())) return null;
  const parts = Object.fromEntries(
    ALGIERS.formatToParts(instant).map((part) => [part.type, part.value]),
  );
  return {
    date: `${parts.year}-${parts.month}-${parts.day}`,
    time: `${parts.hour}:${parts.minute}`,
  };
}

// "8 ديسمبر 14:30", the date and hour in Algiers. Empty when not a date.
export function moment(lang: Lang, iso: string): string {
  const local = algiers(iso);
  return local ? `${day(lang, local.date)} ${local.time}` : "";
}

// "{n} of {max}" with the values put in.
export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (whole, key) =>
    key in values ? String(values[key]) : whole,
  );
}

export function showAll(lang: Lang, count: number): string {
  if (lang === "fr") return `Voir toutes les offres (${count})`;
  if (lang === "en") return `See all offers (${count})`;
  return `شوف العروض الكل (${count})`;
}
