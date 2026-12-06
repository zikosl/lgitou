# Mourajaa: /pricing · Jawla 2 · 2026-12-06
Lens: Nadir · Tel: Galaxy A15 4/128 · 4G 3adia · Tests: T6, T7 · payee w nimro mfrouda m3emmrin (kima talabtou)
Source: web/lib/i18n.ts (ar terms + pricing, fr/en grep), web/lib/pricing.ts, docs/review/pricing-page-v2.md

## Ma3a jawla 1
| # | Qdim | Hala | Dalil |
|---|---|---|---|
| 1 | Blocker payee/WhatsApp | Nqbel rafd (ghir ila t3emmer) | terms.payee "الخلاص يروح لـ {name}" + terms.number "رقم واتساب: {number}" w closedPayee ila khawi. Page ma tkhdemch smiya mkhtara: sa7. Yb9a f lista ta3 Mounir, ma y7sbch Blocker f page |
| 2 | Major raqm f chat | Tsla7 chwiya, nzelha l Minor | terms.pay: "من نفس رقم واتساب المكتوب هنا. ما تخلص لحتى رقm آخر" + smiya sa7ib l7isab f page: nqdr nchouf smiya f BaridiMob qbel ma nconfirmi. Nrfd "RIP f page = khyar Mounir", bsah pattern "ab3at w n3tik raqm" yb9a chwiya |
| 3 | Major 48h | Nqbel rafd, Minor | terms.activate: 48h plafond + ترجيع ولا تمديد 3la khtiyari. Sa7: ma ykhtraw "ghalban 3 s3at" bla 9yas. Nraja3ha f beta |
| 4 | Major tnaqoud | Tsla7 | pricing.final: "السعر نهائي حتى تكمل المدة... نعلموك 15 يوم قبل التجديد" + founding: "الحدود تقدر تتبدل غير عند التجديد". Mt3arodch: ma tbdelch west lmoud. FR 503/439 w EN 796/732 nfs l ma3na |
| 5 | Major cartes | Tsla7 b9a Minor | planLines: "تقريبا {day} في النهار" (week/7, perDay f pricing.ts). Débutant 150/semana = ~21 f nhar, Pro 700 = 100: nfhem l far9. Cartes yb9aw 8-9 lignes |
| 6 | Minor jihaz | B9at | deviceOne/deviceTwo mojoudin; "الحساب ليك وحدك" |
| 7 | Minor garantie jemlaji | Tsla7 | contactFree: "ما نبيعوش السلعة وما نضمنوش الجملاجي" |
| 8 | Minor BaridiMob 9fl | Tsla7 | terms.pay: "ابعثلنا الكابتشر ونشوفو" |
| 9 | Minor texte twil / {taken} | Ma tsla7ch | founding mazal fih "خلّصو لحد الآن: {taken}" w 4 afkar f jomla |
| 10 | Minor FR tu/vous | Tsla7 | grep "vous/votre" = 0 f i18n.ts; final: "tu es prévenu" |

## Jdid (kasserha l-taghyirat)
Walou jdid Blocker/Major.
- J1 Minor: pricing.final: "السعر نهائي" w "إذا تبدلت الأسعار... نعلموك" f nfs sater: yt9ra kheyer lw kan "السعر ما يتبدلش f mouddtek; l-jdid ghir f tjdid". Ma yبdl qarari.
- J2 Minor: l-ligne "تقريبا N f nhar" tzid tol l-carte (kol carte +2 mots f 2 lignes).

## Qarari
- Nsajjel? Iyyeh (free 20/50, contact bla paywall).
- Nkhlas? Iyyeh, b chart payee w nimro m3emmrin (kima fl-package).
- Bech7al? Pro 1 490 DA/30 yom, ba3d ma njarreb free semana. Nfs hsab jawla 1: ~commande wa7da wla zouj ytrja3ha.

## Points /10 (jawla 1 -> 2)
| Me3yar | J1 | J2 | 3lach |
|---|---|---|---|
| Wdouh | 6 | 7 | l-wahda "N f nhar" w l-limit ma3roufa; cartes mazal twal |
| Thiqa | 4 | 6 | payee+nimro f page, "ma nbi3ouch w ma nدmnouch", terms wadha. Nqs: CGU kamla soon, w 3la wa9t la9in payee ysem3ni |
| Qima/sou3r | 7 | 7 | ma tbdl chi: Débutant 990 / Pro 1 490 (0001) |
| Sohoulat khlas | 4 | 5 | WhatsApp w BaridiMob 9fl 7ala mghtiya; mazal OTP + checkbox + 48h plafond |
| Adaa | ma n9drch | ma n9drch | ma kayn screenshot wla build |

## Count
Blocker 0 · Major 0 · Minor 6 (#2, #3, #5, #9 qdam + J1, J2) w #6 kept = 7 Minor lkol.

## Chourout (Blocker/Major)
Walou. Chart wa7ed ma3a Mounir: payee w WhatsApp m3emmrin qbel launch (ex-#1), w nraja3 48h mn beta.

Verdict: 0 Blocker / 0 Major, ila payee w nimro m3emmrin.

## Ma n9drch n7kem
- Visuel/ta7mil 3la 4G (ma kayn screenshot, Glob jawla 1 = 0).
- Wach plan fih jihazin (API).
- Wach yssra ba3d "كمّل في واتساب".
- CGU kamla.

> Mouhakat mebniya 3la docs/research/algerian-seller-reality.md, machi zboun 7a9i9i. Les entretiens m3a bay3in 7a9i9iyin yghlbou had ra2y.
