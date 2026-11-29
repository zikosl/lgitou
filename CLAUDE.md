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
