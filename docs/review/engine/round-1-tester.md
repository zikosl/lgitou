# Review: Engine, ecrans ta3 recherche (package-v1) · Round 1 · 2026-11-30

Lens: Nadir (A15, 4G 3adiya) + Rym l taswira · Screens 360x740 (screenshots, ma jerrebtch l app live)
Mahma: 9ri screenshot ta3 ichhar, nheb l jomla w se3r. Jerrebt T1 (taswira + crop), T2 (muqarana), T3 (ma l9inach). T4-T7 ma kaynch f had l version.

## 1) L'impression lowla
F 10 tawani fhemt: nsawwer produit, ywerrini chkoun ybi3ou bel jomla w b ch7al. Zr «صوّر ولا اختار من الغاليري» bayen, w nimero batal mektoub fou9. Ma jani ta chak wach ndir.

## 2) Qrari
- Nesta3mlou? Ih, bessah l muqarana mazal tkhellini n7awwes f Telegram.
- Nkhalles? Ma nqderch n7kem: ma kaynch prix wla plans f had l version (qasd).

## 3) Molahadat
| # | Mochkil | Dlil | 3lach yedderr | Niveau | Iqtira7 |
|---|---|---|---|---|---|
| 1 | Quantité minimum bla wa7da | Ha9i9a: `results-ar` «12 000 دج للدزينة» + «الأقل: 6»; «30 000 دج بالكرطونة» + «الأقل: 6». `OfferCard.tsx` yktab l ra9m bark | Ra2yi (Nadir): 6 7abbat wla 6 kratin? 6 kratin = 180 000 دج. Lazem n3ayet bach nefhem | Major | «الأقل: 6 حبات»; ila l wa7da ma tet3rafch, qoul «الوحدة ما مكتوبةش» |
| 2 | Nimero: ghir «عيّط», ma kach WhatsApp wla copier bayen | Ha9i9a: koul cartes fihom «عيّط 0550…» w «Telegram». WhatsApp yban ghir ila l jomlaji nchar lien wa (`contact.ts`). Hnaya ywaslek 3la WhatsApp (R6) | Ra2yi: nheb nab3at taswira «مازال كاين؟». Lazem nsajjel nimero b yeddi. Rym ma t7ebch t3ayet | Major | L nimero mobile: zr WhatsApp wla «انسخ النيمرو» 7da «عيّط» |
| 3 | Bach n3awed n9os, nebda mel zero | Ha9i9a: vide photo y9oul «جرب تقص المنتج مليح» w ma fih ghir «رجوع» (`empty-ar` nafs l layout). «رجوع» yrajja3 l accueil, machi l crop (`SearchApp.tsx` 43-46) | Ra2yi: n3awed nkhtar screenshot mel galerie w n9os. Nafs l 7aja ila screenshot fih 2 produits | Major | Mel nata2ij: zr «عاود قص التصويرة» b nafs taswira |
| 4 | Taswira ta3 l'offre sghira w ma tetkebbarch | Ha9i9a: `results-ar` taswira ~96 px; `OfferCard.tsx` img bla lien; package ma yzkarch agrandissement. Taswirti ma tbanch f nata2ij | Ra2yi (Rym): ma nqderch nchouf la coupe, la couleur, le modèle. Lazem «شوف البوست» w Telegram (data, wa9t) qbel ma n3ayet | Major | Tap 3la taswira = kbira f l app, w rjou3 l nafs blasa |
| 5 | Badge «موثوق» bla tafsir | Ha9i9a: `i18n.ts` `verified`; `OfferCard.tsx` ybeyyno ila `verified`. Footer: «ما نضمنوش الجملاجي». mvp-plan: badge "Later". Ma banch f screenshots | Ra2yi: chkoun wettqou? Ila tkhda3t b 3arboun, nloum lguitou | Minor | N7iwh f had l version, wla chr7 s7i7 ta3 ch'mena tahqiq |
| 6 | Virgule 3arbiya f FR/EN | Ha9i9a: `results-fr` «Tailles: M، L», `results-en` nafs l 7aja | Tban ghalta, ma tbeddelch qrari | Minor | Virgule latine f FR/EN |
| 7 | Ma kach kifach nwassel Lguitou | Ha9i9a: accueil: ghir disclaimer, la nimero la «شكون حنا» | Ra2yi: ila nimero ghalet, l chkoun nqoul? (R5 «aucune réponse»). Ma kach flous daba | Minor | Lien contact f footer qbel l beta |

## 4) Wach khdem mli7 (li ybeddel qrari)
- Nimero w source f koul carte, batal, w l'appel bayen f l'écran lowel. Hnaya Free ma ya3tich contact (R6): hada sabab nji.
- «يعني 1 000 دج للحبة», «العدد ما مكتوبش», «السعر ما مكتوبش»: ma ykhtar3ouch ar9am.
- Sdaqa: «ما لقيناش نفس المنتج اليوم» qbel «موديل قريب», w offre 41 youm m3alma «تأكد مع الجملاجي قبل ما تخلص».

## 5) Notes /10
| Critère | Note | 3lach |
|---|---|---|
| Wodouh | 8/10 | Darija s7i7a w parcours qsir; #1 yghalet |
| Thiqa | 7/10 | Date, source, disclaimer kaynin; #5, #7 |
| Qima / se3r | ما نقدرش نحكم | Ma kach prix |
| Paiement | ما نقدرش نحكم | Ma kach paiement |
| Performance 3la téléphone | ما نقدرش نحكم | Ghir accueil 82 KB (local); nata2ij w 4G ma tqassouch |

## 6) Chourout bach nwafeq
- [ ] (#1) Koul «الأقل» m3ah wa7da, wla mektoub belli l wa7da ma tet3rafch.
- [ ] (#2) Carte b nimero mobile fiha WhatsApp wla copier bayen.
- [ ] (#3) Mel nata2ij photo (7atta vides), tap wa7ed yrajja3 l crop b nafs taswira.
- [ ] (#4) Tap 3la taswira ta3 l'offre ybeyyenha kbira bla ma nkhroj mel app.

## Ma nqderch n7kem 3lih
Daqqat l recherche (data synthetique, screenshot ichhar 7a9i9i fih texte), crop b sba3, écran «راهو يقلّب…», sor3a, Telegram/appel wach yet7ellou f téléphone.

> Simulation mabniya 3la docs/research/algerian-seller-reality.md, machi client 7a9i9i. Les interviews m3a vendeurs 7a9i9iyin yghelbou had ra2y.
