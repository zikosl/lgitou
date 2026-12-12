# Lguitou (لقيتو): project memory for Claude Code

## What it is
Algerian web app (PWA first) that aggregates wholesale offers published publicly in Telegram channels. Online sellers (COD, dropshipping, Facebook/Instagram/TikTok stores) search by photo (including competitor-ad screenshots, with crop) or by name in Arabic/French/Latin Darija, see wholesale price, unit, min quantity, wilaya, offer date, source channel and the wholesaler's published contact, compare the same product across wholesalers, get similar products when there is no exact match, set arrival alerts, and follow an "arrived today" feed.
Owner: Mounir (Tébessa), building solo with Claude Code. Competitor: hnaya.me.

## Read first
- docs/architecture.md · docs/search.md · docs/mvp-plan.md · docs/brand.md
- docs/decisions/ (all recorded decisions, newest wins)
- docs/research/algerian-seller-reality.md (real-world facts about our users)

## Token rules (save usage, keep quality)
- Team = docs/team-roster.md. Don't re-read all agent or skill files; open only the ones you call now.
- Daily decisions: call only the 2-3 members the topic needs (roster "Call for"), plus a veto holder if money, law or architecture is touched.
- Full council (all relevant members + head-manager) only at the end of each chapter: Week 1, Engine (Gate 1), Accounts & limits, Beta (Gate 2), Launch (Gate 3).
- Read files in parts (grep, offsets), not whole, when you need one section. Don't re-read a file you just wrote.
- Internal text (log.md, agent-to-agent reports, notes, commit messages): terse caveman style, facts and numbers only, no filler.
- Never terse: code, tests, decision records, and every user-facing text (Darija, humanized). Quality first.

## Team and how decisions are made
- 19 agents in .claude/agents (head-manager decides; algerian-seller-tester tests as a real customer).
- Any decision touching money, law, scope, architecture, data or brand → `council` skill. Vetoes: juriste (illegal/legal exposure), cfo-comptable (loss per paying user), cto-architect (not buildable/runnable solo).
- Before any public page, ad, pricing change or release → `review-loop` skill until 0 Blocker / 0 Major.
- Irreversible or money-spending actions (purchases, filings, contracts, launch) need Mounir's explicit OK.

## Decisions so far
- 2026-11-29 · Name: Lguitou / لقيتو (docs/brand.md).
- 2026-11-29 · Stack: Python + Telethon, Redis, small LLM extraction, OpenCLIP + pHash, PostgreSQL + pgvector, FastAPI, Next.js PWA, one VPS (docs/architecture.md).
- 2026-11-29 · 0001 Pricing (approved by Mounir): Débutant 990/30 d, 2 590/90 d · Pro 1 490/30 d, 3 890/90 d · Business 3 900/30 d, 9 990/90 d (3 accounts). Prepaid, manual WhatsApp renewal, no auto-renew, no yearly. Wholesaler identity, channel link and contact never paywalled. Founding price lock for first 300 payers or until 2027-03-31. docs/decisions/0001-pricing.md
- 2026-11-29 · 0002 (approved): first payment preselects 30 days, renewal 90. C2 void.
- 2026-11-29 · 0003 (owner decision): NO refund guarantee (free plan = trial; legal refunds only: down > 48 h, not activated in 48 h, double payment, wrong amount). NO daily limits: weekly (reset Sunday 00:00 Algiers) + monthly (30 days from activation/signup, 90 d = 3×30, no rollover). Photo week/month · name week/month: Free 20/50 · 40/100 (3 offers per search) · Débutant 150/400 · 500/1 200 · Pro 700/2 000 · 2 000/5 000 · Business per account 1 400/4 000 · 4 000/10 000. Hidden burst limit in Redis. docs/decisions/0003-weekly-monthly-limits-no-guarantee.md
- 2026-12-01 · 0009 Accounts & limits (chapter start): email OTP daba (Google/Telegram mba3d), ACCOUNTS=on défaut (off ghir APP_ENV=local), quota f Postgres + burst Redis, gating f serveur, saved = référence bla contact, Pixel ghir consent + flag. docs/decisions/0009-accounts-chapter-start.md
- 2026-12-07 · 0010 Gate 3 (mqtara7): NO-GO public, ma kayen la paiement; GO beta mseker ~50 majjani b chourout. docs/decisions/0010-gate3-launch.md
- Legal setup at launch: auto-entrepreneur (IFU 0.5%, 5M DA/year cap → start EURL file at 3.5M DA rolling 12 months). Confirm activity code with ANAE; open questions for a lawyer in docs/legal/.

## Autopilot
Work queue: docs/autopilot/queue.md · log: docs/autopilot/log.md · skill: autopilot · unattended runner: scripts/run-autopilot.ps1 (restarts 1 min after the usage-limit reset).

## Conventions
- User-facing text: Algerian Darija in Arabic script by default; French/English versions; RTL first; humanized (no AI tone, no em dashes, no fake numbers, no fake scarcity, no income promises).
- Name spelling: Lguitou (Latin, "gu") · لقيتو (Arabic, ق).
- Code: small PRs, tests for every quota/permission rule, no secrets in git, search photos never stored.
- Estimates are labeled as estimates; facts carry a source and date.

## Langue interne (Mounir)
- Kol chi interne yetkteb b Darija b horouf latines (kima: "kmlt W1-3, tests OK, STOP: lazem Docker"): log.md, rapports ta3 agents, decisions/, councils/, commits, w l'output f terminal.
- Les termes techniques yb9aw b français/anglais.
- Exception: texte li ychoufou l'client f site/app/pubs yb9a b Darija b l'arabe (kima docs/brand.md).

## Economie + Anti-boucle (Mounir)
- Council kamel (equipe kamla) GHIR 2 marrat f kol chapitre: CHAPTER START (plan, qbel awel task) w CHAPTER END (verdict). Max 150 kelma l kol 3odw.
- Binathom (west chapitre): khdem direct. Ila tji decision hakika (flous, 9anoun, scope, architecture, data, brand) = MINI-COUNCIL: 3ayet ghir 2-3 agents li yhemmouhom b diqqa (chouf docs/team-roster.md), swal wa7ed wadeh, kol wa7ed max 80 kelma w yqra ghir l'fichiers dyalou. Vote: veto ta3 juriste/cfo-comptable/cto-architect yghleb. Kteb natija f log.md b ster wa7ed. Ma t3ayetch l'equipe kamla w ma t3awedch round.
- Ma t3awedch tqra fichier kbir kamel: grep w les lignes li tlzmek.
- Kol jawla jdida tqra ghir CLAUDE.md, docs/team-roster.md, w 20 derniers lignes ta3 log.md.
- Qbel ma tkemmel jawla: kteb f log.md resume court (wech dert, wech ba9i, fichiers).
- ANTI-BOUCLE: ila nafs l'mochkil (nafs test yfachel, nafs erreur, nafs task bla progrès) tkrrer 2 marrat, 7bes: kteb f log.md `BLOCKED · NN · l'mochkil b kelmat qsar · wech jerrebt · wech ykhssni mn Mounir` w 7bes. Ma t3awedch 3rd marra.
- Bug s3ib wela decision kbira: kteb `STOP "Mounir: 7el claude b /model opus"` w 7bes.

DECISION 0007: aucun blocage juridique. LEGAL_GATE=off, data/ autorise. Ignorer les STOP/BLOCKED de 0006. Commencer par queue.md section 0007.

DECISION 0008: Gate 1 reporte, taches 14-17 debloquees. Commencer par queue.md section 0008.
