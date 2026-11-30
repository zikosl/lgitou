# 0006 · CHAPTER END Engine / Gate 1: chapitre ma khlasch, khdma sghira (C) mba3d BLOCKED

- Date: 2026-11-30
- 7adrin: cto-architect, juriste, cfo-comptable, product-manager, customer-voice (simulation), qa-tester, search-ml-engineer, ingestion-engineer (bla round 2)
- Statut: mqarrar (C + veto juriste); msi7, srf w afa3il Mounir = recommandations
- Qabel l tarajo3: na3am (l qrar). Msi7 ta3 data: la, donc ma yetdarch bla OK Mounir
- Date revue: 2026-12-07
- Lazem mouwaf9at Mounir: na3am

## Le qrar

**Chapitre Engine ma khlasch. Gate 1 ma t9assch (0/200): la nja7 la fchel.** P60 [x]; 07-13 yeb9aw [~]. Gate 1 ma tbeddelch: 200 taswira test, top-5 ≥ 70%. **Release: la.** Semaines 5-6 (14-17) yet2ajlou. **Ikhtiar C:** 5 tasks docs (≤ 1 yom, estimation), mba3d autopilot yekteb BLOCKED w yehbes. Srf: 0 DA.

### 1. Khdma masmou7a bla Mounir (had l liste bark)

| # | Khdma | Critère "khlas" |
|---|---|---|
| T1 | juriste: brouillon accord mol l qanat (+ consentement tsawer bayya3in l eval), f docs/legal/ | Yghtti: collecte, stockage, LLM, embeddings, tsawer, tel, mudda, sa7b = msi7. Marqué brouillon + [LAWYER]. Ma yetba3tch. Ma yw3ed b délai sa7b (ex. 48 h) ghir ila procédure mktouba |
| T2 | juriste: as2ila lawyer, f docs/legal/ | Fih: O-1, O-2, O-4, 18-07 / ANPDP / transfert barra, "relevant users" (accord mol l qanat yekfi?), clause 3amma, base légale ta3 tel, 44 post, W1-4, screenshots pubs (`public_ad`) f eval, "validation" AI, posts qbel l'accord |
| T3 | backend-dev: procédure msi7 b yed (44 post) f docs/legal/ | Compteurs qbel w mba3d (mba3d = 0), liste DB + dossiers, marquée "ma tjerrbetch". Agent ma ylancihach |
| T4 | product-manager: docs/backlog.md | Ster l kol: risques ingestion 1-3, script sa7b, scheduler, garde accord f collector, Minor #7 w N3, suppression compte, docs/release-checklist.md, costs.md na9es; kol wa7ed "yblocki chnou" |
| T5 | head-manager / autopilot: log.md + queue.md | Council msajjel, tasks 07-13 [~], 14 ma tebdach, ster BLOCKED b afa3il Mounir |

**Ma kach code (Python wela web) f had l jawla.** `.venv` pytest ma yetlancach f had l runner, donc ay code Python jdid yeb9a bla test. Ma ndourouch 3la l blocage; agents ma ybeddlouch permissions.

### 2. Veto jdid juriste: yet-tabbeq

**Bla collecte 7ta accord ktabi.** Men lyoum: 0 run ta3 collector (dry-run w fetch ta3 qanawat t.me b agents dakhlin), l ay qanat bla accord. Yeghleb "≤ 5 qanawat" ta3 0004/0005. Veto 0005 (AI) yeb9a. Comparaison W1-4 li tlanci dry-run tet2ajel l mba3d l'accord. Task 03 li teqra t.me tehbes tani.

### 3. 44 post (3 qanawat)

**Mjemdin men daba:** 0 extract, index, cluster, textindex, eval wela démo 3lihom.
**Recommandation l Mounir: msa7hom qbel 12-07** (DB, offres, tsawer, data/sample, pages HTML; data/verify: juriste y2akkad). **Irreversible: walou ma yetmsse7 bla OK Mounir.** Trade-off: nkhsrou sample 30 w pages li t3ayer 3lihom parser; ma yfidouch AI (bla backfill). Bla run ta3 collector, purge auto ma tdourch: HTML (7 j) lazem msi7 b yed ~12-06/07. Ila Mounir rfed: yeb9aw mjemdin, risque 3lih, juriste y3awed ychouf.

### 4. Risque ingestion (mt2akked f code): yetsallah

`api/lguitou_api/search/index.py` `_ALLOWED` yechrot ghir `c.ai_consent_at IS NOT NULL`. `extract.py` yechrot `p.posted_at >= c.ai_consent_at`. Indexer y9der y7seb embeddings l tsawer qbel l'accord. Lyoum walou ma t7seb (poids ma kaynin).
- **Fix:** zid `AND p.posted_at >= c.ai_consent_at` f `_ALLOWED` (yghtti `_PENDING` w `_STORE`) + tests (taswira qbel l'accord: la; mba3d: na3am).
- **Waqtach:** awel task code, ki tests Python yweliw ymchiw (STOP 4). Critère: commit + REQUIRE_DB=1, 0 fail 0 skip.
- **Blocage:** `lguitou_api.search.index` mamnou3 3la data 7a9i9iya qbel had critère.
- Trade-off: bug yeb9a f code kama yom, bessah ma ndakhlouch code bla test. Index yet3ammar ghir b posts mba3d l'accord: Gate 1 yet2akhkher (mudda ma n3arfouhach).

### 5. STOP Mounir (recommandations, b tertib)

1. **Lawyer:** devis + as2ila T2, rad qbel 12-07. Thaman majhoul, barra cap 25 000 DA (Mounir wafe9 3la l cap, log 11-29 23:27). Ma kach khlas bla OK dyalek. Cfo yekhsso tani cash disponible.
2. **44 post:** OK wela la 3la msi7 (T3), qbel 12-07.
3. **Accords ktabiyin 5 qanawat:** tqder tes2alhom daba; imda w envoi ta3 texte ghir mba3d rad lawyer.

L ba9i:

4. Tests Python: lanci b yedek wela qarrar regle l runner.
5. Wafe9 3la regles docs/eval/README.md; mba3d 20 dev b accord (total eval 25-70 h, estimation).
6. OK poids CLIP (≈ 350-600 MB, estimation).
7. Mba3d accord: W1-4 b browser.
8. API key: **ma techrihach daba**; mba3d accord + rad transfert, prepaid $10 max, bla auto-reload.
9. Mba3d accord w index: 30 JSON b yed, mba3d 200 test.

## Les votes

| 3odw | Vote | Sabab |
|---|---|---|
| cto-architect | C | 07-13 [~]; B tet2ajel; C ≤ 1 yom (estimation) |
| juriste | C b chrout + **veto** | 0 accord; B ded, A la; bla collecte |
| cfo-comptable | C | 0 srf; lawyer ghir b devis + OK. Bla veto |
| product-manager | C (bla Minor) | ghir brouillons yqerrbou Gate 1 |
| customer-voice (simulation) | C, advisory | 0 offres, taswira 503: 7ta wa7ed ma ykhelles lyoum |
| qa-tester | C (bla Python jdid) | release la; code bla pytest = bla verification |
| search-ml-engineer | C | bla accord w poids ma n3ayro walou |
| ingestion-engineer | C | tasks yestennaw browser, accord, key; 3 risques mel code |

8/8: C.

## 3lach had le qrar

1. Gate 1 ma yet9assch: 0/200, 0 accord, ma kach poids, key, 0 embeddings (search-ml, qa).
2. B tebni comptes/quotas fo9 0 offres, w 0005 ajjlha (PM, cto, juriste).
3. A tkhalli bla brouillon accord w as2ila, li bihom yetfek l blocage (PM, juriste).
4. 706 tests Python men run li fat, ma tbeddel code api/ingest men temmak; code jdid daba ma yetjerrebch (qa, ingestion). Web: 15 unit + 14 e2e (API mockee); review-loop R3: 0 Blocker, 0 Major, 2 Minor (simulation, data synthetique).
5. Veto juriste f domaine dyalou (exposition perso ta3 Mounir). Thaman sghir: bla accord data ma tfid la AI la Gate 1.

## Khilaf, w 3lach fatnah

- juriste / qa: Minor masmou7 (web yetjerreb b npm). PM: bla Minor. Khtarna backlog bark: N3 cosmetique, #7 yestenna nimero, lazem qbel beta.
- ingestion: backlog fih risques 1-3; l fix yestenna tests. Mqboul. Ktiba daba b [~] rfednaha (qa).
- cto / cfo / PM: accords f rtba 2. Juriste: msi7 f rtba 2. Khtarna juriste: 3andou date (12-07), khfif, ynaqqes risque perso. Talab accords ma yestennach msi7.
- 0004 / 0005 "collecte ≤ 5": batlet b veto jdid. Parser ma yetjerrebch 3la pages jdad.

## Risques w kifach nraqbouhom

| Risque | Métrique | Seuil li y7el le qrar |
|---|---|---|
| Lawyer | rad 3la O-2 | bla rad f 12-07, wela rad "la" / "accord ma yekfich": council scope (source data) |
| Accords | accords ktabiyin | 0 f 12-07: council scope |
| 44 post | OK msi7 | bla qrar f 12-07: juriste ychouf |
| Veto | runs collector wela AI bla accord | 7ala wa7da: kolchi yehbes |
| Index bla fix | embeddings > 0 qbel fix | 7ala wa7da: msi7 embeddings b OK Mounir + council |
| Couverture (5 qanawat, 200 taswira) | positifs `in_index=yes` | ma nwaslouch 200 (estimation: momkin): council |
| Modèle CLIP 3la screenshots | top-5 dev | < 70%: council search |
| Code [~] bla verification | tasks code jdid bla pytest | > 0: yet2ajel merge |

## Tasks

- [ ] juriste: T1, T2
- [ ] backend-dev: T3
- [ ] product-manager: T4
- [ ] head-manager / autopilot: T5, mba3d BLOCKED
- [ ] STOP · Mounir: 1-9
- [ ] Yestenna STOP 4: search-ml / backend: fix `_ALLOWED` + tests

## Sources w rapports

- docs/councils/2026-11-30-engine-chapter-end/ (00-08)
- docs/decisions/0005-engine-chapter-start.md · docs/autopilot/log.md · docs/review/engine/
- Code t2akked 2026-11-30: api/lguitou_api/search/index.py, ingest/lguitou_ingest/extract.py
