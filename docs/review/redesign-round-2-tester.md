# Review: redesign 0015+0016 (ar, mobile 390px) · jawla 2 · 2026-12-07

Lens: Nadir · A15, 4G 3adiya · 3 captures statiques (r2-*), ma klikit 3la walou
Tasks: T1 (home), T6 (khlas)

## 0) Remarques ta3 jawla 1
| # | Remarque | 7ala | Dalil |
|---|---|---|---|
| 1 | Nafs les limites f 4 plans | fixed | r2-pricing: taswira 20/50, 150/400, 700/2000, 1400/4000; smiya 40/100, 500/1200, 2000/5000, 4000/10000. Kima 0003 |
| 2 | Historique des prix li ma kaynch | fixed | home-full: «تاريخ السعر مازال ما كاينش في الموقع، هاد المخطط مثال» |
| 3 | BaridiMob bla RIP | not fixed | r2-pricing: ghir «رقم CCP». RIP «ki Mounir y7ettou» machi dalil |
| 4 | Waqt l'activation | fixed | fo9 «كمّل في واتساب»: «من 5 حتى 45 دقيقة»، 08:00 حتى 24:00، 48 sa3a max |
| 5 | Chkoun mourakom | partly | bloc khlas fih nimrou WhatsApp w «Test Payee» (valeurs test). Home w footer: la smiya, la wilaya, la contact |
| 6 | «تجربة كاملة» | fixed | home: 7 ayam, kol l'3orod w mqarana, b 3adad bu7outh ta3 majani |
| 7 | Filtre wilaya f Pro | fixed | carte Pro: «فلتر وصل اليوم بالولاية والفئة» |
| 8 | Alertes bla lien | fixed | home: bouton «التنبيهات» |
| 9 | Paragraphe twil qbel les prix | not fixed | r2-pricing: blok kthif b ktiba sghira fo9 «مدة الباقة» |
| 10 | «شنو» | fixed | ma kanch capture; `web/lib/i18n.ts:247` fih «كتب واش تقلب عليه» |

## 1) Awel impression
Fhemt bla ta3ab: nsawer, nelqa jomlaji, nimrou blach. Les prix daba 3andhom ma3na.

## 2) Qrari ka client
- Nsajel? Ih. Majani, nimrou ta3 jomlaji f kol 3ard, w 7 ayam nchouf l'mqarana.
- Nkhalles? Mazal. Nkhalles b BaridiMob w ma 3andich RIP, w ma na3refch l'mas'oul.
- Ch7al bla taraddod? 1 490 DA (Pro): 2 000 taswira f chhar b nos soum Hnaya Pro (2 900 DA, 200 f nhar), taqriban commande wa7da ta3 pub.

## 3) Les remarques li bqaw
| # | Remarque | Dalil (wech cheft) | 3lach tdorni | Niveau | Iqtira7 |
|---|---|---|---|---|---|
| 3 | BaridiMob bla RIP | 7a9i9a: «BaridiMob ولا CCP»، ghir CCP yatnsakh; home fih «RIP / CCP» | Rayi: nwqef f l'khlas | Major | RIP b bouton copier |
| 5 | Ma na3refch chkoun | 7a9i9a: smiya w WhatsApp ghir f bloc khlas ta3 pricing | Rayi: khlast arbon w ghaber lmoul; nheb nchouf chkoun qbel ma nsajel w nkhalles | Major | Smiya, wilaya, WhatsApp f footer |
| 9 | Paragraphe twil | 7a9i9a: fo9 pricing | Rayi: nfoutou | Minor | 2 stoura |
| 11 | «تقريبا في النهار» mahsouba ghir mel semana (fatetni f jawla 1) | 7a9i9a: Pro «2000 في الشهر (تقريبا 100 في النهار)»; 100 x 30 = 3 000. Nafs l'7aja f plans lokhrin | Rayi: ida mchit b 100 f nhar nkhallas l'7ad qbel ma ykmel chhar. L'arqam s7a7 7daha, ma tbeddelch qrari | Minor | Qsem 3la chhar wela na77iha |
| 12 | Jdida: capture ta3 carte مجانية fiha limites ghaltin | 7a9i9a: capture «التنبيهات: 3، المحفوظات: 50، وصل اليوم كامل»; 0001 w `api/lguitou_api/db/seed.py:64-67`: 1, 10, 10. Mock f `web/e2e/pricing.spec.ts:8-17` | Ida l'site ywarri hakda, ynaqsouni men li wa3dtouni. Seed s7i7, donc artefact | Minor | 3awed capture b valeurs ta3 seed |

## 4) Wech khdem mli7
- Kol plan b arqam ta3ou: daba nfhem wech nechri.
- «نيمرو الجملاجي بلاش في كل عرض»: Hnaya Free ma ya3tihch.
- «5 حتى 45 دقيقة» qbel l'zer: ma nkhafch nestenna youmayn.

## 5) Notes /10
| Critère | Note | 3lach |
|---|---|---|
| Wodou7 | 7/10 | (1) w (2) tsellhou; bqa blok twil |
| Thiqa | 6/10 | (2) tsella7; (5) mazal |
| Qima mqabel prix | 7/10 | (1) tsella7 |
| Souhoulet khlas | 5/10 | (4) tsella7; (3) mazal |
| Performance f tilifouni | ma naqdarch nahkom | captures ma ywarrouch poids wela vitesse |

## 6) Chourout bach nwafeq
- [x] (1) Kol carte fiha limites ta3ha, mtab9a m3a 0003
- [x] (2) Ma kayen ta page twarri historique ka feature mawjouda
- [ ] (3) RIP bayen w yatnsakh f bloc khlas
- [x] (4) «5 حتى 45 دقيقة» w swaya3 l'khidma f bloc khlas
- [ ] (5) Smiya ta3 mas'oul w WhatsApp ybanou bla ma nabda khlas

## Ma naqdarch nahkom 3lih
- Résultats, carte ta3 3ard, crop, «ما لقيناش», quota wall, wech yssra ba3d «كمّل في واتساب»: ma kanch captures.
- Pricing kima ychoufou visiteur bla compte.

> Simulation mabniya 3la docs/research/algerian-seller-reality.md, machi client 7a9i9i. Les interviews m3a vendeurs 7a9i9iyin yghelbou had rray.
