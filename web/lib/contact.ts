// Links to what the wholesaler published. The values come from collected posts:
// anything that is not a known kind of address stays plain text.

export interface Contact {
  kind: "call" | "telegram" | "whatsapp" | "link" | "text";
  label: string;
  href: string | null;
}

const LINK_HOSTS = [
  "instagram.com",
  "facebook.com",
  "fb.com",
  "fb.me",
  "m.me",
  "tiktok.com",
  "vm.tiktok.com",
  "linktr.ee",
];
const WHATSAPP_HOSTS = ["wa.me", "wa.link", "api.whatsapp.com", "chat.whatsapp.com"];
const TELEGRAM_HOSTS = ["t.me", "telegram.me"];

// "+213550123456" -> "0550 12 34 56", with no-break spaces (see amount()).
export function showPhone(phone: string): string {
  const local = phone.startsWith("+213") ? `0${phone.slice(4)}` : phone;
  if (/^0[567]\d{8}$/.test(local)) {
    return local.replace(/^(\d{4})(\d{2})(\d{2})(\d{2})$/, "$1\u00a0$2\u00a0$3\u00a0$4");
  }
  return local;
}

export function phoneContact(phone: string): Contact {
  const dialable = /^\+?\d{6,15}$/.test(phone);
  return {
    kind: dialable ? "call" : "text",
    label: showPhone(phone),
    href: dialable ? `tel:${phone}` : null,
  };
}

// A web address on one of the given hosts, or null.
export function safeUrl(value: string, hosts: string[]): URL | null {
  const text = /^[a-z][a-z0-9+.-]*:/i.test(value) ? value : `https://${value}`;
  let url: URL;
  try {
    url = new URL(text);
  } catch {
    return null;
  }
  if (url.protocol !== "https:" && url.protocol !== "http:") return null;
  if (url.username || url.password || url.port) return null;
  const host = url.hostname.toLowerCase().replace(/^www\./, "");
  if (!hosts.includes(host)) return null;
  url.protocol = "https:";
  return url;
}

export function handleContact(handle: string): Contact {
  const telegram = /^@([A-Za-z][A-Za-z0-9_]{3,31})$/.exec(handle);
  if (telegram) {
    return { kind: "telegram", label: handle, href: `https://t.me/${telegram[1]}` };
  }
  for (const [kind, hosts] of [
    ["whatsapp", WHATSAPP_HOSTS],
    ["telegram", TELEGRAM_HOSTS],
    ["link", LINK_HOSTS],
  ] as const) {
    const url = safeUrl(handle, hosts);
    if (url) return { kind, label: url.hostname.replace(/^www\./, ""), href: url.href };
  }
  return { kind: "text", label: handle, href: null };
}

export function postUrl(value: string): string | null {
  return safeUrl(value, ["t.me"])?.href ?? null;
}
