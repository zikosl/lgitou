# S1 · bge-m3 3la had l PC (2026-12-01)

Natija: **ma nzidouhch daba.** Recherche b smiya teb9a: full-text + clé phonétique + trigram (RRF).
Règle ta3 queue 0008: "garder si OK sinon phonetique+trigram".

## 9yas (estimation)
`py -3.12 -S scripts/venv_run.py scripts.measure_text_model` · 2 mrat, bla ay download:
4 layers b poids aleatoires, wa9t mdrob f 6; RAM 7sab men 3adad les paramètres.
PC: 7.4 GB RAM, 12 threads (torch yesta3mel 6), Docker w l collecteur yemchiw.

| Wach | Qima |
|---|---|
| Paramètres | 567 M |
| Poids f RAM: fp32 / fp16 / int8 | 2.11 / 1.06 / 0.53 GB |
| RAM fra4a f l wa9t ta3 9yas | 1.4 GB |
| Disque fra4 | 2.8 GB |
| Recherche wa7da (16 tokens) | ~235 ms (akber run ~350 ms) |
| 32 titres (index) | ~4.5-4.9 s, ya3ni ~7 titres f thanya |

## 3lach la
1. RAM: fp32 (2.11 GB) akbar men l fra4 (1.4 GB), w mazal CLIP f l API (poids ~0.6 GB). Had l PC deja Docker restarta fih b RAM kamla (log 2026-11-30).
2. Disque: les poids ~2.3 GB (estimation) 3la 2.8 GB fra4in. Postgres w l collecteur yo7bsou ila l disque kml.
3. Latence wa7dha OK (budget ta3 recherche mazal fih blasa). Machi hiya l mochkil.

## Ma tjerrbch
- Qualité ta3 recherche m3a / bla bge-m3: ma kach eval (Gate 1 meqeddem, 0008).
- fp16 / int8: int8 yebghi fichiers ONNX ta3 wa7ed akhor (ma3andnach confiance mel awel) wela quantification li lazemha les poids kamlin.

## Yetraja3 ila
VPS wela PC b ≥ 4 GB RAM fra4a w ≥ 6 GB disque, w ykoun 3andna 30+ recherche li t-fachel b phonétique+trigram (liste mel table `searches`, `best_tier = 5`).
Colonne `offers.text_emb` w l'index HNSW deja f schema.
