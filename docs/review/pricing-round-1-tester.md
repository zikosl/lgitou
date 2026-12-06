# Mourajaa: /pricing · Jawla 1 · 2026-12-06
Lens: Nadir (+ Anis shwiya) · Tel: Galaxy A15 4/128 · Connexion: 4G 3adia · Tests: T6 (nkhlas), T7 (sahbi), 10 sec
Screenshot web/e2e-screens/pricing-ar.png: ma kaynch (Glob = 0 résultat). Njm n7kem ghir 3la texte + PricingView.tsx.

## 1) Awel intiba3
Fhemt: "khlas moussbaq 30 wla 90 yom, ma kaynch renouvellement auto" (pricing.intro), w nimro ta3 l-jemlaji bayn f kol les plans (pricing.contactFree). Hadi t3jebni. Ba3d, 4 cartes kol wa7da 8-9 lignes: ghadi nscrolli bzaf 9bel ma nkhtar.

## 2) Qarari
- Nsajjel? Iyyeh. 3lach: free plan b limites 20/50 (0003) nجرب bla flous w contact ma ymchich paywall.
- Nkhlas? Mn b3d. 3lach: nkhlas l shi wa7ed ma n3rfouch (payee placeholder), w raqm BaridiMob yjini ghir f WhatsApp (terms.pay), w activation 48h.
- Bech7al nkhlas bla ma nteraddad? Pro 1 490 DA/30 yom ghir ba3d ma nشوف payee/WhatsApp 7a9i9i w nجرب free semana. Débutant 990 (Hnaya Starter 1 000, R6 selon persona) wla Pro 1 490 (Hnaya Pro 2 900): 9arib m3a Hnaya Starter, rkhes 3la Hnaya Pro. 1 490 DA = nrba7 commande wa7da wla zouj (marge ~ 500-1 000 DA/commande, R2 unsourced).

## 3) Jadwal
| # | Mol7adha | Dalil | 3lach | Khotora | Iqtirah |
|---|---|---|---|---|---|
| 1 | Nkhlas l "payee" bla smiya w bla nimro f page | «7a9i9a»: package "Known open points": payee w WhatsApp placeholders; PricingView: ila !PAYEE_NAME => terms.closedPayee, "الخلاص مغلوق دروك". | «Ra2yi Nadir»: ma n3rfch li-mn nb3at; deposit scam (R3). Page li ma tqolch ly n7awel lih tchbah scam. | Blocker (tswa7 ghir ila t3emmer qbel launch) | Smiya kamla + nimro WhatsApp mchoufin 9bel ma nختار, mm 9bel sign-in |
| 2 | Raqm BaridiMob/RIP ma ytkteb 7ta f WhatsApp | terms.pay: "نبعثولك الرقم ولا RIP في واتساب" | «Ra2yi»: li ytlob flous w y3ti raqm f chat = pattern scam li n3rfou (R3). Ma 3endich preuve 9bel nخلص. | Major | Raqm RIP/CCP + smiya ta3 sahb l7isab fl page, nshoufhom qbel ma nبعث |
| 3 | Activation 48h | terms.activate "في 48 ساعة على الأكثر" | «Ra2yi»: "نهار كامل ونستنى؟" nkhlas wnkhalli promo/produit yfout. Hnaya activation b WhatsApp (R3) wla page ma tqolch wa9t. | Major | Wa9t 3adi mktoub (ex: "ghalban f s3at"), wla heures d'ouverture; 48h = plafond |
| 4 | Tnaqoud: "السعر نهائي" vs "الحدود تتبدل بإشعار 15 يوم" | pricing.final: "السعر نهائي وما يتبدلش حتى تكمل المدة"; pricing.founding: "الحدود تقدر تتبدل بإشعار 15 يوم" | «Ra2yi»: nkhlas 90 yom (3 890 DA) w ndir hsab 3la 700 photo/semana; wach ybedlou l7oud f west lmoud? Nhess bli kayn piège. | Major | Wa7ed qanoun: l7oud ma tbdelch f west lmoud li khlst 3lih (wla 9ol wache ybdl w mnin) |
| 5 | Ma kaynch tawdih "wach nkhlas 3lih" b l-wa7da ta3i | planLines: 8-9 lignes/carte (photo/semana+chhar, name, offers, today, alerts, saved, device). 4 cartes = ~35 lignes bla tableau; chaque carte t3awed 30 w 90 w radio kayn kaml. | «Ra2yi Nadir/Anis»: nskip. Ma nفرّ9ch bin Débutant w Pro ghir b arqam; "150/400 vs 700/2000" ma ykhsh f ras: kam produit f nhar? | Major | Ligne waħda l kol carte "mnasb l: ..." b wa7dat li ysma3 (ex: ~20 recherche photo f nhar), wla tableau 3 colonnes |
| 6 | Sahbi/cousin: Pro = jihaz wa7ed? | pricing.starts "الحساب ليك وحدك"; planLines deviceOne/deviceTwo; accounts f Business ghir | «Ra2yi»: sahbi ydkhel b nafs compte = ghadi ndir. Khasni nعرف bli ghadi y9fl: Business 3 900 DA = qrib 3x Pro, mchi mbrr l cousin wa7ed. Ma n9drch n7kem 3la ay plan fih jihazin (pricing.ts ykhdem b devices_max mn API). | Minor | Wdh f carte men plan fih jihaz/jihazin |
| 7 | Ma kayn lach "ma ykhlasch 3la jemlaji" | pricing.contactFree: "تخلص على الأداة برك" ... ma kaynch 9ol "ma nدmnouch l-jemlaji" f page | «Ra2yi»: ila jemlaji ma jawebch w khsert, n7ssha Lguitou. Nbghi nشوف wache mskoun m3a. | Minor | Sater: "Lguitou ma tbi3ch w ma tdmnch l-jemlaji" |
| 8 | Wa9t BaridiMob y9fl | terms.refund: double paiement, montant erroné; ma kaynch 7ala "transfer 9fl, ma 3rftch ila kharej flous" | «Ra2yi»: 3ndi tjriba hadik (R3). Ma n3rfch chnou nb3at (capture? ref?). | Minor | Jomla: "ila BaridiMob 9fl, ba3t l capture/ref w nchoufo" |
| 9 | Texte twil w denses | pricing.reset (3 phrases f ligne), pricing.founding (4 idées, "خلّصو لحد الآن: {taken}") | «Ra2yi Anis»: ma yqrach. "{taken}" ila 0/7 ybayen t7at twa9o3 fake wla ma3ndhoumch nass. | Minor | Qssar; ma t3rdch taken ila sghir |
| 10 | FR: tu/vous khlt | plan.* "Tu es déjà..." vs pricing.* "Vous payez l'outil seulement" | Ma ybdl qarari. | Minor | Wa7ed seul |

## 4) Wach khdem mlih
- Nimro l-jemlaji w lien channel bayin f kol plan, 7ta free (contactFree). Hadi li t3jebni, ma n7ssch bli nkhlas 3la scam.
- "مازال ما كاينش" (historique, CSV, Play Store, CIB/Edahabia) ma t7ottch fake features. Nthiq akthar.
- "Aucune garantie" w 4 7alat ma3rouf (terms.refund): 9asi bsah wadh, w free plan = trial.

## 5) Points /10
| Me3yar | Note | 3lach |
|---|---|---|
| Wdouh | 6 | Darija nqiyya w la3ba mfhouma; la7ssal 4 cartes tawila w 7oudoud ma yet7awlouch l commandes |
| Thiqa | 4 | payee/WhatsApp placeholders, raqm yji f chat, "pas de garantie", ma kayn li-ydmen lia l-page |
| Qima/sou3r | 7 | Débutant 990 ≈ Hnaya Starter; Pro 1 490 < Hnaya Pro 2 900 (persona R6, ma 3awedtch tchek) |
| Sohoulat khlas | 4 | Sign-in OTP + checkbox + WhatsApp + raqm f chat + 48h; ma kaynch plan B ila BaridiMob 9fl |
| Adaa mtwaqqa3 | ma n9drch n7kem | Screenshot ma kaynch; prix jayyin mn API (loading state) w ma 3ndi 7ta mqyas |

## 6) Chourout (Blocker/Major)
- [ ] #1 smiya sa7ib l7isab w nimro WhatsApp 7a9i9iyin (machi placeholder) mchoufin f page 9bel ma nختار.
- [ ] #2 RIP/CCP wla raqm BaridiMob + smiya mktoubin f page (machi ghir f chat).
- [ ] #3 wa9t activation 3adi mktoub ila kan akther mn 48h plafond.
- [ ] #4 jomla wa7da f 7oudoud: ya ybdlou wla la f west lmoud li khlast 3lih (ya3ni pricing.final + founding ma yt3arodch).
- [ ] #5 kol carte fiha jomla wa7da "mnasb l..." b wa7dat mfhouma, wla tableau mqarna Débutant/Pro/Business.

## Ma n9drch n7kem 3la
- Visuel / taille / ta7mil 3la 4G: screenshot ma kaynch w ma tchfarch.
- Wach plan fih jihaz wa7ed wla jihazin (3la API).
- Wach yssra ba3d tap "كمّل في واتساب" w ba3d l-khlas.
- CGU kamla (summary ghir, "soon": ytnachar 9bel launch).
- Prix Hnaya lyoum (a5dt mn persona R6, ma checkitch).

> Mouhakat mebniya 3la docs/research/algerian-seller-reality.md, machi zboun 7a9i9i. Les entretiens m3a bay3in 7a9i9iyin yghlbou had ra2y.
