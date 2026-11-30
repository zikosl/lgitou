# Review: Engine, ecrans ta3 recherche (package-v2) · Round 2 · 2026-11-30

Lens: Nadir + Rym l taswira · Screens 360x740 (screenshots + code `web/`, ma jerrebtch l app live, ma khdemtch les tests)
Mahma: T1, T2, T3.

## 1) Les mochkils 1-7
| # | Niveau | Etat | Dlil |
|---|---|---|---|
| 1 Quantité min | Major | tsalla7 | `results-ar`: «الأقل: 6 (تأكد: حبة ولا كرطونة؟)» f koul carte. Nefhem belli lazem nsaqsi. Bqa N1 |
| 2 Nimero / WhatsApp | Major | tsalla7 | «انسخ النيمرو» f koul carte (`results-ar`, `close-ar`); `OfferCard.tsx` 129-138; e2e 310 ytchecki «0550000000». Bqa N2 |
| 3 3awed qass | Major | tsalla7 | `close-ar`: «عاود قص التصويرة»; `SearchApp.tsx` 150-154, taswira w box mahfoudin. `empty-ar` hiya recherche smiya; cas photo vide f e2e 335-346 |
| 4 Takbir taswira | Major | **la** | `zoom-ar`: tap y7ell fenêtre, bessah taswira ~96 px, qad la miniature. Sbab: `globals.css` `.row img { height: 96px }` yelha9 7atta l viewer; `.viewer img` ma ybeddelch height. Test (ligne 322) ychouf ghir width, donc yfout |
| 5 Badge «موثوق» | Minor | tsalla7 | Ma bqach f `i18n.ts` w `OfferCard.tsx` |
| 6 Virgule FR/EN | Minor | tsalla7 | `results-fr`, `results-en`: «M, L» |
| 7 Contact Lguitou | Minor | la (backlog) | Footer bla nimero |

## 2) Les refus
- **WhatsApp mel nimero (#2)**: nqbel. Ra2yi (Nadir): zr WhatsApp 3la nimero ma fihch WhatsApp yddi l walou. Nansakh w nlsaq, w hada kan f chart ta3i.
- **Wa7dat l kmiya (#1)**: nqbel. Ila l data ma fihach, ahsen tqoul «تأكد» men tkhtare3. `min_qty_unit` yb9a f backlog.
- **Contact Lguitou (#7)**: nqbel l had l version (ma kach flous, ma zal ma tnecherch). Lazem qbel beta.

## 3) Mochkil li bqa w jdid
| # | Mochkil | Dlil | 3lach yedderr | Niveau | Iqtira7 |
|---|---|---|---|---|---|
| 4 | Taswira ma tetkebbarch | Fo9 | Ra2yi (Rym): nwarrek, tban fenêtre w nafs taswira sghira. Mazal lazem Telegram bach nchouf modèle | Major | Taswira b 3ard l'écran; test ytchecki l hauteur li tban |
| N1 (jdid) | Question ta3 l wa7da naqsa | `results-ar` carte «12 000 دج للدزينة»: «حبة ولا كرطونة؟», dzina ma kaynach | Ra2yi: 6 dzayen momkin, w ma ysaqsinich 3liha | Minor | «تأكد: حبة، دزينة ولا كرطونة؟» |
| N2 (jdid) | Zouj nimerouwat = zouj zrar kif kif | `OfferCard.tsx` 129-138: koul nimero «انسخ النيمرو» bla ra9m; ma banch f screenshots | Ra2yi: ma n3arfch ama wa7ed nansakh | Minor | Zr 7da nimero ta3ou, wla fih l ra9m |
| 7 | Ma kach kifach nwassel Lguitou | Footer | Kima round 1 | Minor | Qbel beta |

## 4) Notes /10
| Critère | Note | 3lach |
|---|---|---|
| Wodouh | 9/10 (kan 8) | #1 tsalla7 |
| Thiqa | 8/10 (kan 7) | #5 tna7a; #7 mazal |
| Qima / se3r | ما نقدرش نحكم | Ma kach prix |
| Paiement | ما نقدرش نحكم | Ma kach paiement |
| Performance 3la téléphone | ما نقدرش نحكم | Ma tqassetch |

## 5) Chourout
- [x] (#1) «الأقل» mektoub belli l wa7da lazem tet2akked.
- [x] (#2) Copier bayen 3la carte b nimero.
- [x] (#3) Tap wa7ed yrajja3 l crop b nafs taswira.
- [ ] (#4) Tap 3la taswira ta3 l'offre ybeyyenha kbira bla ma nkhroj mel app.

Mazal ma nwafeqch: bqa chart wa7ed (#4).

## Ma nqderch n7kem 3lih
Daqqat l recherche (data synthetique), copier w zr rjou3 3la téléphone 7a9i9i, sor3a.

> Simulation mabniya 3la docs/research/algerian-seller-reality.md, machi client 7a9i9i. Les interviews m3a vendeurs 7a9i9iyin yghelbou had ra2y.
