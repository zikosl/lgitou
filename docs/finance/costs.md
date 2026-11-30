# Costs ta3 AI (estimation, ma t9assch b run 7a9i9i)

## Facts (source + date)
- Claude Haiku 5.5, prompt ≤ 100k tokens: $0.10 / MTok input, $0.50 / MTok output. platform.claude.com/docs/en/about-claude/pricing, 2026-11-30.
- Sample ta3 30 bost (local, 2026-11-30): texte mghetti moyenne 73 caractères, max 221.

## Estimation par post (cfo, 0005: 1097 in + 390 out tokens, ma t9assch)
| Posts | USD |
|---|---|
| 1 | 0.0003 |
| 1 000 | 0.31 |
| 60 000 | 18.3 |

- Cap ta3 0005: projection ≤ $75. cto qaddar $0.0011-0.0016/post: 60 000 = $66 7ta $96. Lazem 9yas 3la 30 bost 7a9i9iyin (mba3d l'accord) qbel ay qrar.
- Taux $ → DA: ma t2akkdnach. Ma n7esbouch b DA 7ta yet2akked.

## Hard stop f l code
- `LLM_BUDGET_USD` obligatoire: bla budget ma kach appel.
- Qbel kol appel: dépense li fatet (table `llm_usage`) + pire cas ta3 had l'appel ≤ budget. Pire cas ≈ $0.0025 (max_tokens 4096), donc budget < $0.003 = 0 appel.
- Appel bla réponse (réseau, 5xx): pire cas yeb9a mahsoub.
- Key: prepaid $10 max, bla auto-reload (0005 STOP 4). **Ma techrihach daba.**

## Na9es
- Vision (prix wast taswira): ma kach f l code, cost ma t9assch.
- VPS, domaine, embeddings: ma dakhlouch f had l'fichier.
