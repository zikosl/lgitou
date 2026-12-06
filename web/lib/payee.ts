// Who receives the payments, shown before the WhatsApp link. Set at build time
// in NEXT_PUBLIC_PAYEE_NAME. Empty: no WhatsApp link, so nobody is asked to pay.
export const PAYEE_NAME = (process.env.NEXT_PUBLIC_PAYEE_NAME ?? "").trim();

// The accounts the money goes to, also fixed at build time and never written in
// the code. An empty one is simply not shown.
export const CCP_NUMBER = (process.env.NEXT_PUBLIC_CCP_NUMBER ?? "").trim();
export const RIP_NUMBER = (process.env.NEXT_PUBLIC_RIP_NUMBER ?? "").trim();
