---
name: review-loop
description: Final quality loop for any Lguitou deliverable (offer, pricing page, ads, flows, screens, a built feature). The algerian-seller-tester tries it as a real Algerian seller and lists problems; the team fixes them; the tester re-tests; repeat until no Blocker or Major issue is left. Use with /review-loop <what to review>, and always before a launch or a public page.
---

# Review loop: tester → team → tester … until final

## Inputs
- The deliverable as the customer sees it, in one file: `docs/review/package-vN.md` (copy, screens described step by step, prices, flows) or a running build URL.
- The tester: `.claude/agents/algerian-seller-tester.md` (research in `docs/research/algerian-seller-reality.md`).

## Round N
1. **Test.** Launch `algerian-seller-tester` on `package-vN`. He writes `docs/review/round-N-tester.md` in his fixed format: first impression, decision as a customer, issues table (# · issue · evidence · why it hurts · Blocker/Major/Minor · suggestion), what worked (max 3), scores /10, exit criteria. From round 2 on he first marks every previous issue: fixed / partly / not fixed, with evidence.
2. **Triage (head-manager).** Each issue goes to its owner role: copy → darija-copywriter; screens/flow → ui-ux-designer; price/plans → cfo-comptable + growth-marketer; legal/trust wording → juriste; feasibility/performance → cto-architect; payments/support → support-ops. An issue may be rejected only with a written reason (e.g. illegal, loses money, contradicts a recorded decision); the tester sees the reason next round.
3. **Fix (in parallel).** Each owner proposes concrete changes for its issues (exact new text, new step, new limit) in `docs/review/round-N-fixes-<role>.md`. Changes that touch a recorded decision (e.g. 0001-pricing) need the council skill, not a silent edit.
4. **Merge (head-manager).** Writes `package-v(N+1).md` with all accepted fixes and a changelog at the top: issue # → what changed / rejected + why.
5. **Stop rule.** Stop when the tester reports 0 Blocker and 0 Major, or after 4 rounds (then the head-manager lists what's left and asks the owner). Minor issues go to the backlog.

## Tester neutrality (enforced by head-manager)
- No issue without evidence from the package. No praise or criticism for its own sake.
- No moving goalposts: a fixed issue stays fixed unless the fix broke something else (then it's a new issue with evidence).
- He judges only what's in the package; anything else = "ما نقدرش نحكم".

## Output to the owner
Darija summary: how many rounds, issues per severity per round (table), what changed, what was rejected and why, final scores, and the final package file.
