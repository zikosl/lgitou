# Council brief · CHAPTER END Week 1 · 2026-11-29

## Question
Close Week 1? Under which conditions may Week 2-4 (Engine, queue 07-13) start? What must Mounir do first, in what order? Which open points below get decided now?

## Facts (shared baseline, 2026-11-29)
| # | Result | State |
|---|---|---|
| 01 | monorepo skeleton: api/ ingest/ web/ infra/, docker-compose.yml, Makefile, README run section | written, never run. Image tags + PyPI pins from memory |
| 02 | api/lguitou_api/db: migrations 0001-0004, migrate.py, seed.py, tests | written, SQL never applied to a DB |
| 03 | docs/channels/list.md | NOT DONE: 0/50 channels verified (WebSearch + WebFetch refused) |
| 04 | ingest/lguitou_ingest: t.me/s collector, synthetic fixtures, tests | written, never run, real t.me/s markup never seen, 0/5 channels |
| 05 | Telethon | STOP: needs Mounir (dedicated Telegram account, api_id, api_hash). No Telethon code |
| 06 | docs/eval/README.md + labels.template.csv | written |

- Permissions refused in this run: docker, make, pip, pytest, git add, WebSearch, WebFetch. So: 0 tests executed, 0 commits (only commit in repo: "start").
- Money spent: 0. No server, domain, account or API key created. docs/mvp-plan.md lists "domain + server" in Week 1: not bought (needs Mounir).
- Week 1 target (docs/mvp-plan.md): 50 channels in 4 categories, domain + server, collector tested on 5 channels, 200 test photos collected. Photos collected: 0.
- Screens built this week: none (web/ is a placeholder). So review-loop has no new screen to test. docs/review/package-final.md (pre-build) passed earlier: 0 Blocker / 0 Major.

## Open points
- A. Channel gap: who fills 50, how, minimum needed to start the Engine.
- B. Collector legal/data (not reviewed by a lawyer): Telegram terms on automated reading of t.me/s; wholesaler photo reuse; phones kept in raw_posts.body and in optional saved HTML; deleted posts not detected; channel status 'removed' stops collection but erases nothing (promise: removal in 48 h); deleting a channel row allows re-adding it.
- C. Eval set: queue + docs/search.md say 200 photos. QA proposes 300 = 200 test positives (gate) + 40 test negatives + 60 dev (thresholds and model chosen on dev). Estimate 25-70 h of Mounir's time. Matching rules: colour/size variant = same product. Storing redacted competitor-ad screenshots + seller photos: legal? verbal consent enough?
- D. Offer age: .claude/agents/ingestion-engineer.md says expire after 14 days unless reposted; package-final R2-04 shows up to 60 days (older than 30 flagged). Collector now collects 60 days (changed today). Which expiry rule?
- E. Schema deferred: payments, founding seats (task 21), saved offers, alerts, price history, reports, removal_requests, events; sessions/OTP assumed in Redis; undefined: mid-period upgrade, quota during extension days. juriste personal-data map missing.
- F. Category set: DB seeds 6 (clothing, home-kitchen, phone-accessories, beauty, kids, other); channel list + eval use 4.
- G. Task 07 (LLM extraction) needs an API key in .env (paid) and 30 real posts.

## Rules for members
Read only what your angle needs. Nothing can be executed and no web access works in this run: label anything unchecked as unverified. Report ≤ 250 words, terse, format: رأيي / علاش / الأرقام / المخاطر / واش نحتاج / صوتي (موافق / موافق بشروط / ضد). Don't commit, don't touch docs/autopilot/.
