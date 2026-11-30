# Backlog · لقيتو

2026-11-30 · 0006 T4. Khdma li mazal ma bdatch. Ma tetbda 7ta tji nubtha (queue.md wela decision). Qrar jdid ybeddel had l liste.

2026-11-30 (0007): B1 (b `LEGAL_GATE=on`), B6 w B8 khlsou (R1, G4). B2-B5, B7 mazal.

## Code Python
| # | Khdma | Source | Yblocki chnou |
|---|---|---|---|
| B1 [x] | `search/index.py` `_ALLOWED`: zid `p.posted_at >= c.ai_consent_at` + tests (qbel: la; mba3d: na3am) | 0006 §4 | index 3la data 7a9i9iya (08, 10, Gate 1). **Awel task code** |
| B2 | Sa7b: script wa7ed li yemsa7 texte, fichiers, HTML, sample w offres bla model, w ydir `status = 'removed'`; mudda mktouba | ingestion risque 2 · accord A3 · 0004 | accord texte 8, privacy policy, imda |
| B3 | Tsajjel mudda ta3 accord (début, fin) f DB | ingestion risque 3 | accord li fih date ta3 nihaya |
| B4 | Garde accord f collector: bla `ai_consent_at` = 0 qraya | veto 0006 · accord A6 | collecte jdida (daba veto b yed bark) |
| B5 | Scheduler: purge 60 j w HTML 7 j bla collector | accord A2 · cto | accord texte 7, VPS |
| B6 [x] | `products.title` yet3awed yet7seb ki offre tetna7a men groupe | accord A4 | sa7b kamel |
| B7 | Post mamsou7 f Telegram yetmsa7 3andna | accord A5 · 0004 | lancement public |
| B8 [x] | `min_qty_unit` f extraction w carte | review-loop #1 | seller ma yefhemch "الأقل: 6" |

## Web (yetjerreb b npm)
| # | Khdma | Source | Yblocki chnou |
|---|---|---|---|
| B9 | Contact Lguitou f footer (yestenna numéro WhatsApp Business) | review-loop #7 (Minor) | beta |
| B10 | FR: "?)" wa7dha f ster | review-loop N3 (Minor) | walou (cosmétique) |
| B11 | Zr "bellegh" + endpoint (yestenna code Python) | log task 12 | retrait / scam report qbel beta |
| B12 | Page "wsel lyoum" + `/today` | 0005 (yet2ajel) | MVP kamel |

## Produit, QA, docs
| # | Khdma | Source | Yblocki chnou |
|---|---|---|---|
| B13 | Suppression compte (task ma kaynach f queue) | qa | release, politique de confidentialité |
| B14 | `docs/release-checklist.md`, e2e bla mock, test 3la Android 7a9i9i | qa | release |
| B15 | `docs/eval/README.md` §3: consentement ktabi, machi b l fom (0004) | juriste, accord A8 | jam3 tsawer bayya3in |
| B16 | `docs/finance/costs.md`: zid vision, VPS, OTP, ads; 9is marge | cfo | qrar thaman w API key |
| B17 | Validation m3a 5 bayya3in 7a9i9iyin | customer-voice | beta (simulation ma tekfich) |
| B18 | `docs/roadmap.md` ma kaynch (backlog hada jdid) | PM | walou daba |

## Yet2ajel (0005)
bge-m3 · CLIP multilingue · Redis limits · vision LLM · Telethon (STOP 05) · VPS · >5 qanawat · tasks 14-17 (ba3d Gate 1).
