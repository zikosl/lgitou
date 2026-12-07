# 0015 Redesign (2026-12-06)

Model: `docs/design/home-prototype.html` + `REDESIGN.md`. Ma tdfe3 walo online.

## Natija
- Tests web: unit 32/32, e2e 44 pass + 3 skipped, typecheck OK, build OK. Tests Python ma tlanceawch (API ma tbeddlatch).
- Lighthouse mobile `/ar` (preview local, simulation): performance 86, accessibility 100, LCP 3.4 s, TBT 210 ms, CLS 0.04, 418 KiB.
- ar/fr/en, 390 px w 1366 px: overflow horizontal 0.
- Ma tjerrebch 3la téléphone s7i7.

## Bug qdim tsella7
`/saved`, `/alerts` w liaison Telegram: web kan y3ayet `/api/search/...`, l'API 3andha `/saved`, `/alerts`, `/telegram/link` (404). Les tests e2e kanou yjawbou f blaset l'API donc ma banch. Zedt `web/tests/routes.test.ts`.

## Wech bddelt 3la l'modèle (Mounir yverifi)
- Modèle gal "ki ynzel s-si3r yji tanbih": ghalet, les alertes ta3na ghir 3la 3ard jdid. Texte tsella7.
- 7ieydt "7atta lou fiha logo wela wejh mghetti": ma 3andnach mesure.
- "Pro fih tanbihat": kamel les plans fihom alertes. Texte: "bu7outh w tanbihat kther".
- "5 7atta 45 daqiqa, 08:00-24:00" (men REDESIGN.md) tzad f l'accueil m3a "48 sa3a 3la l'akthar" (li f les CGU). **Wa3d jdid: ila ma tqderch tweffih, ne7ih.**
- Démo: amthila m3elmin "مثال" (bla requête, bla quota, bla compte). La vraie recherche: photo ta3 l'user, w laser yban waqt l'attente.
- Curseur custom w badge dayer: ma tdarouch.

## Avant / après (`docs/review/redesign/`)
| Page | Avant | Après |
|---|---|---|
| Accueil mobile | ![](redesign/before-mobile-ar-home.jpg) | ![](redesign/after-mobile-ar-home.jpg) |
| Accueil bureau | ![](redesign/before-desktop-ar-home.jpg) | ![](redesign/after-desktop-ar-home.jpg) |
| Today | ![](redesign/before-desktop-ar-today.jpg) | ![](redesign/after-desktop-ar-today.jpg) |
| Pricing | ![](redesign/before-mobile-ar-pricing.jpg) | ![](redesign/after-mobile-ar-pricing.jpg) |
| Account | ![](redesign/before-mobile-ar-account.jpg) | ![](redesign/after-mobile-ar-account.jpg) |
| Saved | ![](redesign/before-mobile-ar-saved.jpg) | ![](redesign/after-mobile-ar-saved.jpg) |
| Alerts | ![](redesign/before-mobile-ar-alerts.jpg) | ![](redesign/after-mobile-ar-alerts.jpg) |

Accueil kamel: `redesign/after-*-home-full.jpg`.

## 0016 · page pricing (2026-12-06)
- Blok chourout wa7ed: «الخلاص والاسترجاع» + «الحدود والمدة». Refund yban marra wa7da.
- «الخلاص ما محلولش» tne7at (3 langues). Bla numéro WhatsApp wela bla payee: «زر واتساب ما راهوش باين... ما تبعث حتى دراهم».
- Cartes jdad (4 f bureau, 1 f mobile), animation khfifa, `prefers-reduced-motion` respecté. Prix w limites kif kanou.
- CCP/RIP men env (`NEXT_PUBLIC_CCP_NUMBER`, `NEXT_PUBLIC_RIP_NUMBER`). Qrar: ybanou ghir m3a payee + numéro WhatsApp (bach wa7ed ma ykhallesch bla tari9a ytfa3al).
- Tests: unit 32/32, e2e 49 pass + 3 skipped (consent, lazem Pixel ID fake), typecheck OK.
- Captures (payee w CCP ta3 test):

| Mobile 390 ar | Bureau 1280 ar |
|---|---|
| ![](redesign/0016-pricing-ar-390.png) | ![](redesign/0016-pricing-ar-1280.png) |

## Bach tchoufou f 3100
Wqqef l'serveur web l9dim (Ctrl+C), mba3d:

```powershell
cd web
$env:API_URL = "http://127.0.0.1:8010"
npm install
npm run build
npm run start -- -p 3100
```

Qbel ay page publique: skill `review-loop` (mazal 3la had l'design).

## 0017 · review jawla 2 (2026-12-07)
| Accueil | Pricing |
|---|---|
| ![](redesign/r2-mobile-ar-home.jpg) | ![](redesign/r2-pricing-ar-390.png) |

Natija: `redesign-round-2-tester.md`. 0 Blocker, 2 Major (#3 RIP, #5 smiya/contact: Mounir), #11 w #12 tsal7ou mor l-jawla, #9 backlog.
