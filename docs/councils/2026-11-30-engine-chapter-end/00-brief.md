# Brief · CHAPTER END Engine / Gate 1 · 2026-11-30

## Swal
1. Wach l chapitre khlas? Gate 1 (200 taswira, top-5 ≥ 70%) wach halto?
2. Wach nkhedmou daba, bla Mounir? Ikhtiarat:
   - A: nhebsou kolchi (BLOCKED) 7ta Mounir yfok STOP.
   - B: nebdaw semaines 5-6 (14-16) qbel Gate 1 (0005 qal: yet2ajel).
   - C: ghir khdma sghira li tfok Mounir: brouillon accord mol l qanat + as2ila lawyer (0005, mazal ma tdarouch), backlog Minor, mba3d BLOCKED.
3. Chnou l 3 afa3il ta3 Mounir b tertib?

## Faits (kolchi yesta3melhom, ma tkhtar3ouch a3dad)
- Queue: [x] 01, 02, 05, 06, W1-1/2/3/5, P60. [~] 03, 04, W1-4, 07, 08, 09, 10, 11, 12, 13.
- Gate 1 ma yet9assch: 0/200 taswira test, 0 dev, ma kach labels.csv, 0 accord ktabi, ma kach poids CLIP, ma kach API key, 0 embeddings.
- DB locale: 44 post (3 qanawat, tjem3ou qbel P60), extract bla key: 7 offres tsawer bla texte, 37 yestennaw.
- Smoke (API 7a9i9iya + web): recherche smiya 200 b 0 offres; taswira 503 photo_search_unavailable.
- Tests Python: 706 pass 0 fail 0 skip (REQUIRE_DB=1, log 11-30). Code api/ingest ma tbeddelch men dak run. Had session ma 3awednahch (permission mablouka).
- Tests web (lyoum): 15 unit pass, build OK, e2e 14 pass (API mockee, Chromium 360x740).
- review-loop ecrans: R1 4 Major · R2 1 Major · R3 0 Blocker, 0 Major, 2 Minor (#7 contact Lguitou, N3 retour ster FR). Simulation, data synthetique. docs/review/engine/
- Perf (estimation locale, poids aleatoires, n=30, bla DB/reseau): decode+hash+embed p50 184 ms, p95 200 ms. Page lowla 79 KB.
- Cost: docs/finance/costs.md (estimation). Ma kach srf msajjel f log. Cap 25 000 DA (0004): Mounir wafe9 (log 2026-11-29 23:27); lawyer barra l cap. (Tas7i7 mba3d rapports: brief lowel qal "mazal STOP", ghalet.)
- 0005 veto juriste: 0 data 7a9i9iya l LLM/embeddings bla accord ktabi. Source telegram.org/tos/content-licensing (résumé 11-30, bla date).
- 0005 tasks li ma tdarouch: brouillon accord, as2ila lawyer, point W1-4 (parser t3ayer 3la 5 pages 7a9i9iyin; wach texte dkhel context: ma t2akkdnach). docs/legal/ ma kaynch.
- STOP Mounir mazalin: lawyer · accords 5 qanawat · OK poids CLIP (≈350-600 MB estimation) · API key (la daba) · regles eval + 20 dev + 200 test + 30 JSON b yed · W1-4 comparaison browser · 0005 revue 12-07.
- Runner (`--permission-mode acceptEdits`) ma yqderch ylanci `.venv` python: tests Python ma yetlancawch bla Mounir yzid regle.

## Regles l 3odw
Max 150 kelma. Darija b horouf latines, termes techniques francais/anglais. Format: raa2yi / 3lach / risques / wach ykhssni / vote (A, B wela C). Qra ghir l fichiers dyalek. **Mamnou3 t7ell data/** (0005). Bla WebFetch.
