# Package: page /pricing (v1, build 2026-12-06)

Source of truth for the texts: web/lib/i18n.ts, sections `pricing`, `terms`, `plan` (ar default, fr, en).
Prices: docs/decisions/0001-pricing.md. Limits: docs/decisions/0003. Founding price lock: first 300 payers or until 2027-03-31.
The tester reads these sections and the screenshot web/e2e-screens/pricing-ar.png if present. He judges only what is there.

## Flow
1. Visitor (not signed in) opens /ar/pricing: sees 4 cards (free, Débutant, Pro, Business), switch 30 / 90 days, price per month, limits per week and month (photo, name), offers per search, today feed, alerts, saved, devices, accounts.
2. Presses "اختار Pro": asked to sign in ("ادخل للحساب باش تكمل"), email + 6-digit code, resend button has a 30 s countdown.
3. Signed in: choice kept (plan + days), rules block, terms summary, checkbox "I read the terms"; the WhatsApp button stays disabled until the checkbox is ticked. The message carries plan, days, price, payee name, email.
4. Payment manual (BaridiMob / CCP receipt on WhatsApp), activation within 48 h, no refund guarantee except the 4 legal cases.

## Prices (DA)
Débutant 990 / 30 d, 2 590 / 90 d · Pro 1 490 / 30 d, 3 890 / 90 d · Business 3 900 / 30 d, 9 990 / 90 d (3 accounts).

## Decisions applied this round
- Business has no CSV and no price history: both are listed under "مازال ما كاينش" (not yet), never as a feature.
- "وصل اليوم" shows the real collection frequency: about every 3 hours (pricing line + /today subtitle, ar/fr/en).
- Wholesaler contact and channel link are never paywalled (stated on the page).
- Founding price text states limit, date, renewal window (7 days) and the 15-day notice.

## Known open points (not judged)
- Payee name and WhatsApp number are placeholders until Mounir fills them.
- Full CGU text is published before launch; the page shows a summary.
