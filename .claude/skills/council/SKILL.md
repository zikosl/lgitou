---
name: council
description: Run a Lguitou team council on any decision (price, feature, architecture, legal, brand, budget, launch). Picks the right members, has each write an opinion with reasons in parallel, optionally runs a cross-review round, then the head-manager decides and records it in docs/decisions. Use with /council <question>, or whenever a decision touches money, law, scope, architecture or brand.
---

# Council: every decision goes through the team

## When
Any decision that touches money, law, product scope, architecture, data, brand or a public launch. Small code changes don't need a council.

## Members (agents in .claude/agents)
Business: cfo-comptable, juriste, market-researcher, customer-voice, growth-marketer, darija-copywriter
Product/design: product-manager, ui-ux-designer, data-analyst, support-ops
Tech: cto-architect, ingestion-engineer, search-ml-engineer, backend-dev, frontend-dev, devops-security, qa-tester
Chair: head-manager

## Steps
1. Frame the question in one paragraph: what is decided, options known, constraints, deadline. Save to `docs/councils/YYYY-MM-DD-<slug>/00-brief.md` with the facts everyone must share (prices, FX rate with date, competitor facts with URLs). Members must not each invent different baseline numbers.
2. Pick members from docs/team-roster.md. Normal decision: only the 2-3 the topic needs + the veto holder it touches. Full council (cfo-comptable, juriste, cto-architect, product-manager, customer-voice + specialists) only at the end of a chapter (see CLAUDE.md token rules) or when the owner asks. Members write ≤ 250 words, terse.
3. Round 1, in parallel: launch each member with the Agent tool (subagent_type = member name), passing the brief. Each writes its report in its own format (رأيي / علاش / الأرقام / المخاطر / واش نحتاج / صوتي) to `docs/councils/.../NN-<member>.md`.
4. Round 2 (when votes split or a veto is raised): send each member a summary of the others' positions; they answer in ≤150 words: change of vote or not, and why.
5. Decision: launch head-manager with all reports. It applies the vetoes (juriste: illegal; cfo-comptable: loses money per paying user; cto-architect: can't be built or run by a solo dev) and writes `docs/decisions/NNNN-<slug>.md` from `docs/decisions/TEMPLATE.md`.
6. Owner sign-off: if the decision is irreversible or spends money (purchase, contract, legal filing, launch), stop and ask Mounir to approve before acting.
7. Turn the decision's tasks into backlog items (product-manager) and update CLAUDE.md "Decisions so far" with one line and a link.

## Output to the owner
A short Darija summary: القرار، الأصوات (table)، علاش، اللي ما اتفقوش، المخاطر، تاريخ المراجعة، والملف.
