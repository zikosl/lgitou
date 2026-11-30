# Ar2a l a3da2 · CHAPTER START Engine (2026-11-30) · mlakhsa

## cto-architect · b chrout, bla veto
Tertib: 08, 07, 10, 11 photo, 13, 09, 11 texte, 12. Bla key/lawyer: ga3 code b fixtures, 09, 9yas CLIP CPU b tsawer synthétiques.
1) [x] = REQUIRE_DB=1 0 fail/0 skip + run local data 7a9i9iya b ar9am (07 cost/bost; 08/10 ba3d O-2; 11 p95<800ms), sinon [~]; 13 [x] machi Gate 1. 2) bost tsawer bla texte: offer bla LLM, tban f photo search. 3) bla arq: raw_posts.status='pending' + worker wa7ed, Redis limits mba3d.
Risque: Gate 1 ma yet9assch (0/200, 5 qanawat, O-1/O-2), CLIP B/32 ma tjerrebch. Estimation: 16-21 yom; LLM $0.0011-0.0016/bost.

## search-ml-engineer · b chrout
Fixtures: 08 pHash/crop/pgvector/fake embedder; 10 vectors synthétiques; 09 normalizer/RRF, bge-m3 men ba3d; eval script (relevance la).
1) poids CLIP: download b OK ta3 Mounir (≈350-600 MB estimation), revision+sha256, test 7a9i9i b commande wa7dha. 2) [x]: 08 poids+tsawer 7a9i9iyin (ba3d O-2)+ms; 10 calibration 3la dev; Gate 1 200 test top-5≥70%. 3) bost taswira bla texte ykhalli offer.
Risque: 5 qanawat coverage da3ifa; 0.90 y9der "same product" ghalet; screenshots overlay.

## ingestion-engineer · b chrout
07 bla key ([~]): schema JSON strict, validator, fake client, mask_for_llm obligatoire, contact regex local, prix ma ytverifach f texte=NULL.
Bost bla texte (bla LLM): offer wa7da/post (item_no=0), champs NULL, tsawer marbouta, expires +60j, raw_post processed; bla texte bla tsawer: skipped; tzad texte: pending, upsert. Bost b texte: yb9a pending.
[x]: 30 bost + expected JSON b yed (data/), accuracy/champ, 0 prix mkhtare3; key b plafond + costs.md; 200 bost eval 9bel beta.
Risque: prix wast taswira, nbaynou "السعر في الخاص" ghalet.

## juriste · b chrout + VETO
VETO: bostat/tsawer 7a9i9iya f LLM wela embeddings bla accord ktabi ta3 mol l qanat (ychedded 0004 S2).
Fait li jabo (resumé, page bla date): https://telegram.org/tos/content-licensing yemna3 scraping/indexing/aggregation w AI; exception AI tleb consentement explicite.
Masmou7: code 07/08/10/11, fixtures, modèles local 3la fixtures, collecte ≤5 kif 0004 (risque ma zal).
1) accord ktabi (LLM, embeddings, tsawer, tel, mudda, sa7b) [LAWYER yekfi?]. 2) LLM: ghir Masked.text, bla tsawer/backfill, provider bla training; transfert barra (18-07) autorisation ANPDP [LAWYER]. 3) purge 60j raw_posts/images/embeddings f DB ma kaynach: lazem + test.
Mamnou3: VPS, cloud, URL, démo, >5 qanawat. Risque: Mounir shakhsiyan; Gate 1 yet7bes.

## cfo-comptable · muwafe9 b chrout
Fait (2026-11-30, https://platform.claude.com/docs/en/about-claude/pricing) $/MTok in/out: Haiku 5.5 0.10/0.50 (≤100k), Haiku 4.5 1/5. Sample 87 caractères moyenne.
Estimation (1097 in+390 out tok, $1=251 DA ma t2akkdch): 5.5 $0.0003/bost, 60k=$18; 4.5 $0.0030, 60k=$183 > cap $75.
1) 07 Haiku 5.5 défaut, key prepaid $10 max bla auto-reload, compteur tokens, hard stop code. 2) qbel backfill: 30 bost, tokens/qualité/DA, projection ≤ cap. 3) docs/finance/costs.md.
Risque: bostat tsawer bla texte = vision calls, cost ma t9assch.

## product-manager · b chrout
Tertib 0004; 08/10/11/13 fixtures; 09 yet2ajel.
[x] = REQUIRE_DB=1 + data 7a9i9iya: 07 prix/unité/min≥90% (estimation), 0 mkhtare3, 0 mobile l LLM, cost; 08/10 [~] 7ta O-2; 11 crop/top-5/test "taswira ma tetkhzench"; 13 top-5 split=test in_index=yes.
1) O-1/O-2 l lawyer qbel 07/12. 2) 20 taswira dev qbel 07/12. 3) Gate ma yetbeddelch (200, 70%).
Risque: code wajed, Gate 1 ma yet9assch.

## qa-tester · b chrout, release la
1) tests: 07 fake LLM, masking 9bel envoi, prix ghayeb=null; 08 taswira recherche ma tetkhzench, >60j makhfiya; 10 seuils 0.90/0.80/0.70, page machi fergha; 11 crop, fichier ghalet, contact dima bayen; 13 <200=STOP, ghalta=miss, baisse>3 points = blocké. 2) DB: bla -n; --test-db lguitou_<task>_test; suite kamla série 9bel signature. 3) [x] = commit + REQUIRE_DB=1 + data/modèle 7a9i9i; fixtures=[~].
Risque: code [~] yetkeddes, seuils bla mesure. Mounir: règles eval + 20 dev (25-70h estimation).
