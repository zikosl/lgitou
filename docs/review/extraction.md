# Extraction Gemini 3la posts s7a7 (0017 Q3, 2026-12-07)

Model `gemini-3.5-flash-lite` · 50 post, bel-nouba mn 6 qanawat · bla ktiba f DB · ghir texte masqué yekhroj.
Script: `py -3.12 -S scripts/venv_run.py scripts.extraction_report 50` · détail (masqué): `data/eval/extraction.jsonl` (hors git).
Cout: **0.016 USD** (plafond 0.8). B had l-rythme ≈ 0.31 USD l 1000 post (estimation).

**Justesse t7asbet b l-yed**: qrit kol post masqué w qarentou m3a l-jawab. Wa7ed bark li 7kam, 50 post: chiffres taqribiya.

## Natija
47 jawab valide, 3 fail (`LLMUnavailable`, ma t3awdouch f had script; pipeline l-haqiqi fih retry).

| Champ | Li kayen f texte | S7i7 | Na9es | Ghalet (yban l'client) |
|---|---|---|---|---|
| Prix (posts, jawab valide) | 33 | 28 (85%) | 5 | 0 |
| Prix (b 3 fails) | 36 | 28 (78%) | 8 | 0 |
| Quantité minimale | 5 | 5 | 0 | 0 |
| Contact (tel / lien WhatsApp) | 34 | 34 trouvés | 0 | ma t7a99aqch |

- Contact yetqra **f l-machine** (masking), machi mn Gemini. 7a99aqna blli kayen w ma bqa 7ta numéro twil f texte li tab3ath; arqam nfeshom ma qarenthomch m3a l-asl.
- 14 post bla prix f texte (jawab valide): 0 prix mkhtara3.

## Li na9es (5)
| Post | Texte | Chnou sra |
|---|---|---|
| 1417 | «سعر 11 الف» (110 DA) | model 3ta raqm akhor, validator refusah |
| 1325 | «سعر 27 الف» (270 DA) | nafs l-7aja |
| 1485 | «13 الف» + «بلكرتون 9.5 الف» | 2 prix l nafs produit: refus |
| 1393 | «سعر 185» bla الف bla دج | refus |
| 1083 | «12 pcs 400 da / 16 pcs 500 da» bla smiya | 0 item |

Validator (`answer.py`) khdem: kol prix ma yetwaf9ch m3a l-maktoub yetne7a, ma yetbddelch.

## Mouchkil sghir
`price_unit = piece` t7at f 3 posts li ma qalouch l-wa7da (Charger one+, فريتاز, Airpods ANKER). Prompt yqol null. Yestahel garde-fou kima `min_qty_unit` (unité maktouba bark). Ma sallahtouch: had l-tâche rapport bark.

## 7oudoud
- Qanat `alanika04`: prix maktoub **f taswira**, texte fih ghir «يتوفر من جديد». Extraction texte ma tjibouch (chouf `stats-verify.md`).
- Ma jerrebtch wilaya: 7ta post f l-échantillon ma ban fih smiya ta3 wilaya.
