# 0005 · CHAPTER START Engine: code b fixtures, bla data 7a9i9iya f AI
2026-11-30 · mqarrar (code); STOP yestennaw Mounir · 7adrin: cto, search-ml, ingestion, juriste, cfo, PM, qa (bla round 2)
## 1. Le qrar
Nkhdmou daba b fixtures. Tertib: **08, P60, 07, 10, 11 photo, 13, 09, 11 texte, 12** (P60 = purge 60 j f DB: raw_posts, tsawer, embeddings + test). Estimation cto: 16-21 yom. **Veto juriste mqboul: ta post wela taswira 7a9i9iya ma tro7 l LLM wela embeddings (7atta model local) bla accord ktabi ta3 mol l qanat.** Ybeddel 0004 S2 (masking wa7dou ma yekfich).
**Bla Mounir:** code ta3 ga3 tasks (07 fake client + schema strict; 08/10 fake embedder + vectors synthétiques; 09 normalizer + RRF), P60, docs/finance/costs.md (estimation), brouillon accord + as2ila lawyer.
- Post tsawer bla texte: offer bla LLM (item_no=0, champs NULL, +60 j mel akhir nashr, processed). Bla texte bla tsawer: skipped. Tzad texte: pending, upsert. Prix NULL: ma nqoulouch "السعر في الخاص".
- Post b texte: yeb9a pending. File: raw_posts.status + worker wa7ed; Redis limits mba3d.

**[x]** = commit + REQUIRE_DB=1 (bla -n) 0 fail 0 skip + run 3la data/model 7a9i9i b ar9am f log. Ghir hakda **[~]** (P60: DB locale, bla model).
| Task | Chart zayed l [x] |
|---|---|
| P60 | test + dry-run b compteurs |
| 07 | 30 post + JSON b yed Mounir; prix/unité/min ≥ 90% (seuil estimation); 0 prix mkhtare3; 0 mobile l LLM; tokens + DA/post; projection ≤ cap |
| 08 | poids (revision + sha256), tsawer b accord, ms mqayssa; taswira recherche ma tetkhzench |
| 10 | seuils 0.90/0.80/0.70 (provisoires) m3ayrin 3la dev; page machi fergha |
| 11 photo | crop, fichier ghalet, contact dima bayen; p95 < 800 ms (cible, estimation) |
| 13 | run 3la ≥ 20 dev; <200 = STOP; ghalta = miss; test + in_index=yes. **[x] machi Gate 1** |
| 09, 11 texte, 12 | data 7a9i9iya; 12: review-loop f CHAPTER END |

**Gate 1 ma tbeddelch:** 200 taswira test, top-5 ≥ 70%; baisse > 3 points = blocké.
## Veto: kifach yet-tabbeq
- Accord ktabi l kol qanat: LLM, embeddings, tsawer, tel, mudda, sa7b (sa7b = mss7).
- Mba3d l'accord: LLM ghir Masked.text, bla tsawer, bla backfill, provider bla training. Transfert barra (18-07) / ANPDP: [LAWYER] qbel awel envoi.
- Agents (Claude = LLM) ma y7ellouch data/; runs locaux ytl3ou ghir ar9am. Log W1-4: parser t3ayer 3la pages 7a9i9iya; ma t2akkdtch wach texte dkhel context: juriste ychouf.
- Collecte ≤ 5 kif 0004 (risque ma zal). Bla run jdid qbel P60. VPS, cloud, URL, démo, >5: mamnou3.

**Source:** https://telegram.org/tos/content-licensing · qritha 2026-11-30 b WebFetch (résumé automatique, machi texte kamel) · page bla date.
- Yemna3 scraping, indexing, harvesting, aggregation wela utilisation data l AI/ML (training, fine-tuning, validation, déploiement).
- Exception: **kol "relevant user" wa7ed wa7ed** ya3ti consentement explicite, éclairé, actif w continu, l dak contenu/chat bark. Terme machi m3arraf: accord mol l qanat y9der **ma yekfich** [LAWYER].
- Clause 3amma: accès l contenu ghir l'usage "ordinary, legitimate, and intended" masmou7. Y9der tmess collecte w produit bla AI zada [LAWYER].
## 2. Les votes
| 3odw | Vote | Sabab |
|---|---|---|
| cto | b chrout | code ymken bla key; Gate 1 ma yet9assch |
| search-ml / ingestion | b chrout | fixtures; poids b OK; post tsawer = offer |
| juriste | b chrout + **veto** | bla accord ktabi ma kach AI 3la data 7a9i9iya |
| cfo | muwafe9 b chrout | Haiku 5.5, cap, hard stop |
| PM / qa | b chrout (qa: release la) | fixtures = [~]; Gate ma yetbeddelch |
## 3. 3lach
1. Veto juriste yghleb; page Telegram tsanned l'interdiction AI, w chart l'exception s3ib.
2. Fixtures tqeddem l code bla risque jdid (cto, search-ml, ingestion).
3. 08 lowel: nos mktoub (cto). P60 qbel data jdida (juriste).
4. [x] b data 7a9i9iya bark: code ma yban-ch khalas (qa, PM).
## 4. Khilaf
- cfo: 9yas cost 3la 30 post qbel backfill, daba: yet2ajel l mba3d l'accord (veto).
- 0004 / PM: 07 lowel, 09 yet2ajel. Khtarna tertib cto; 09 rah f rtba 7.
## 5. Risques
**Kbir:** bla accord ma kach index 7a9i9i, recherche taswira 7a9i9iya, wela Gate 1: **produit ma yetba3ch**, code yeb9a [~]. Hata b accord, couverture t9ill 3la l'idée (njem3ou offres mel qanawat 3amma), w 5 qanawat y9dro ma yekfiwch l 200 taswira (estimation). Ila lawyer qal accord ma yekfich: source data jdida (ex. wholesalers yeb3tou direct) = council scope.
| Risque | Métrique | Seuil li y7el le qrar |
|---|---|---|
| Accord / lawyer | accords ktabiyin; rad O-2 | 0 accord wela bla rad f 07/12, wela rad "la" |
| Data tkhrej | data/ f git, cloud, model | 7ala wa7da: nwaqfou la collecte |
| Code [~] yetkeddes | tasks [~] | code khlas w 0 data masmou7a: STOP |
| Cost (estimation/post: cfo $0.0003, cto $0.0011-0.0016) | DA/post mqayess | projection > $75 |
| Qualité (prix f taswira, overlay, groupage ghalet) | eval dev | prix mkhtare3 > 0 wela top-5 < 70% |
## 6. Tarajo3 w revue
Qabel l tarajo3: na3am (code, tertib). Envoi data l model ma yetrajja3ch, donc mamnou3. Revue: **2026-12-07**. Mouwaf9at Mounir: na3am (STOP).

**STOP Mounir (recommandations):**
1. Qbel 07/12: lawyer (O-1, O-2, O-4, 18-07, "relevant users", clause 3amma). Thaman ma n3arfouhch, barra cap 25 000 DA.
2. Accord ktabi l mwaline 5 qanawat (brouillon juriste, [LAWYER]).
3. Poids CLIP: OK download (≈ 350-600 MB, estimation).
4. API key: **ma techrihach daba**; mba3d accord + rad transfert. Prepaid $10 max, bla auto-reload.
5. Qbel 07/12: règles eval + 20 dev (total 25-70 h, estimation), tsawer bayya3in b accord ktabi. 30 JSON b yed: mba3d accord.
6. W1-4: comparaison parser b browser.

**Yet2ajel:** bge-m3, multilingual CLIP, page "wsel lyoum" (12 bla biha), Redis limits, vision LLM, Telethon, VPS, >5 qanawat, semaines 5-6 (ba3d Gate 1).
## 7. Tasks
- [ ] search-ml: 08, 10, 09 · backend: P60, 11 · ingestion: 07 · qa: 13 + tests · frontend: 12
- [ ] cfo: costs.md · juriste: accord, as2ila lawyer, point W1-4 · Mounir: STOP 1-6

Rapports: docs/councils/2026-11-30-engine-chapter-start/
