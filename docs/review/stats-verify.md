# G6 · 9yas 3la posts mjemou3in (prix f taswira, albums, centimes)

Date: 2026-11-30. Script: `scripts/measure_posts.py` (ghir a3dad). `data/verify/` fih ghir métadonnées ta3 86 qanat (bla posts), donc l'9yas tdar 3la **304 post** mel DB locale (6 qanawat, `t.me/s`, collecte 2026-11-30, 2-4 pages l qanat). Chhadat sghira: ma tmethelch souq kamel.

## 1. Centimes ("الف")

171 / 304 post (56%) fihom prix mktoub f texte. Fihom:

| Kitaba | Posts | % |
|---|---|---|
| N الف / alf = centimes | 150 | 88% |
| N دج / DA | 18 | 11% |
| mot "سعر/prix" + raqm bla unité (yeb9a fergh) | 3 | 2% |
| الف دج · مليون · سنتيم | 0 | 0% |

Par qanat: cosmetiquee1007 91/91 b الف · almgalaxy 54/57 · titosmenages 5/6 · babergros 17/17 b DA.

**Natija:** qa3ida "120 الف = 1200 DA" (G4) lazma: bla biha 9rib 9/10 prix ydi3ou. Mazal ma tverifatch m3a bayya3 7a9i9i.

## 2. Prix f taswira bark

121 post b taswira bla prix f texte. Sample 36 (tartib hash), qrahom Claude b l'3in (machi bayya3, machi OCR):

| Wech f taswira | Sample 36 | Qanat |
|---|---|---|
| Prix matbou3 wadeh ("238 الف" fou9 taswira) | 20 (56%) | alanika04: 20/20 |
| Etiquette b yed (ref, "100 Pcs", arqam): prix machi mt'akked | 8 (22%) | titosmenages: 8/9 |
| Bla prix | 8 (22%) | cosmetiquee1007 6/6 · samicadeux 1/1 · titosmenages 1/9 |

Estimation (par qanat, machi sample kamel): prix matbou3 ghir f taswira ≈ **22% ta3 l posts** (alanika04: 67 post, 0 prix f texte). Etiquettes b yed ≈ 7% zyada.

## 3. Albums

- 14 / 288 post b taswira (5%) fihom 2+ tsawer. `t.me/s` ma ywerrich kol l albums, donc l'raqm l7a9i9i y9der ykoun kber (estimation).
- Chfna l 14 kamlin:

| Naw3 | Albums |
|---|---|
| Produits mokhtalfin | 3 (21%) |
| Nafs l produit, alwan mokhtalfa | 6 |
| Nafs l produit, zawaya mokhtalfa | 5 |

**Natija:** produits mokhtalfin f album ≈ 1% ta3 posts b taswira. Qa3ida R2 (offre wa7da tedi kol tsawer; bzaf offres = taswira l offre ghir ila l 3adad yetmatchi) tekfi daba.

## Wech yetbe3 (qtira7, bla qrar)

1. Qanawat kima alanika04 ma 3andhomch prix bla qraya ta3 taswira (OCR wela vision LLM). Vision LLM mazal "yet2ajel" (0005): ila Mounir bghah, mini-council (cfo: thaman l post, cto).
2. Etiquettes b yed: ma neqrawhomch bla 9yas ta3 daqqa.
3. 3 prix bla unité ("سعر 249"): yeb9aw ferghin. Ma nkhammnoch.

Bach tchouf l sample b 3inik: `py -3.12 -S scripts/venv_run.py scripts.measure_posts --sheets data/scratch/sheets` (barra git, msa7hom mba3d).
