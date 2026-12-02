// Who receives the payments, shown before the WhatsApp link. Set at build time
// in NEXT_PUBLIC_PAYEE_NAME. Empty: the payment stays closed.
export const PAYEE_NAME = (process.env.NEXT_PUBLIC_PAYEE_NAME ?? "").trim();
