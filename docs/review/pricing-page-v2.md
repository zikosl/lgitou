# Package: page /pricing v2 (same source as v1: web/lib/i18n.ts, web/lib/pricing.ts)

## Changelog (round 1 -> v2)
- #1 Blocker payee/WhatsApp placeholders: NOT a page defect. The values are Mounir's (NEXT_PUBLIC_PAYEE_NAME, WHATSAPP_NUMBER); until filled the page closes payment on purpose (terms.closedPayee) instead of inventing a name. Judge the page with a payee filled (e2e build uses "Test Payee"). Stays on Mounir's list.
- #2 Major number only in chat: page now says the number or RIP comes from the same WhatsApp number written on the page, never pay another number (terms.pay). Showing the RIP on the page is Mounir's choice (his account data), listed for him.
- #3 Major activation 48 h: rejected as written. No measured typical delay exists, so no fake "usually X hours". The page keeps "48 h at most" with refund or extension if missed. Real delay goes in once measured in beta.
- #4 Major contradiction: founding text now says limits change only at renewal, with 15 days' notice (ar/fr/en). Matches pricing.final.
- #5 Major cards: each photo and name line now adds an estimate per day ("تقريبا N في النهار", week / 7 rounded).
- #6 Minor: kept (devices lines already shown per plan).
- #7 Minor: added "we do not sell the goods and do not guarantee the wholesaler" (contactFree).
- #8 Minor: added BaridiMob freeze case: send the screenshot (terms.pay).
- #9 Minor: backlog. #10 Minor: FR now uses "tu" in pricing texts.
