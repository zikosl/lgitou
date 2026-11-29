# Council brief · 2026-11-29 · Weekly/monthly limits, no refund guarantee

## What the owner (Mounir) decided today (fixed, not up for a vote)
- D1. Decision 0001 is approved: prices 990 / 1 490 / 3 900 DA for 30 days, 2 590 / 3 890 / 9 990 DA for 90 days, prepaid, manual WhatsApp renewal, no auto-renew, no yearly, founders price lock (first 300 payers or until 2027-03-31), wholesaler identity / channel link / published contact never paywalled, free plan shows 3 offers per search, and all other features of 0001.
- D2. Decision 0002 C1 is approved: first payment preselects 30 days, renewal preselects 90 days.
- D3. **No refund guarantee.** The "3 days / 72 hours, money back if you don't like it" promise is removed. The owner's reason: the free plan already lets people try before paying. So 0002 C2 (72 h from activation) is void.
- D4. **No daily limits.** Limits become weekly and monthly.

Members may flag risks of D3/D4 honestly (one short paragraph max), but the job is to make them work, not to re-open them.

## Questions to answer
- Q1. Numbers: weekly cap and monthly cap per plan, for photo search and name search: Free, Débutant, Pro, Business (per account). Both caps apply at the same time: the weekly cap stops someone burning the whole month in two days; the monthly cap is the total.
- Q2. Reset rules: when does the week reset (fixed day and hour, Algiers time, or rolling 7 days)? When does the month reset (paid: the 30-day period from activation? free: from signup or calendar month)? How do 90-day plans work (three 30-day periods, or one 90-day pool)? Do unused searches roll over?
- Q3. What replaces the guarantee: what we still owe by law or by our own CGU (service down > 48 h, account not activated, double payment, wrong amount) and how to say "no refund if you change your mind" honestly before payment.
- Q4. The fallback rule in 0001 ("if free→paid < 2% at day 60, free drops to 3 photo + 5 text per day"): rewrite it in weekly/monthly terms.
- Q5. Abuse: the CTO used daily caps to stop bulk scraping. With no daily cap, what protects us (technical burst/rate limit invisible to normal users)? Give the number.

## Shared facts (use these, do not invent other baselines)
- Old daily caps (0001 + review C3): Free 5 photo + 10 name · Débutant 30 + 100 · Pro 150 + 500 · Business 300 photo + up to 1 000 name per account.
- Cost per search: CTO ~0.002 DA (photo and name), CFO conservative 0.05 DA. Caption by small LLM ~0.04 DA per post (ingestion side, not per search).
- Searches that return no offer, or only offers older than 30 days, are not counted (package-final §4, FAQ).
- Hnaya.me: Free 20 photo searches/day without contacts; Starter 1 000 DA; Pro 2 900 DA with contacts and 200 photo/day (docs/research/algerian-seller-reality.md).
- 0001 conversion assumptions: daily-capped free ~4% free→paid, monthly-capped free ~2% (customer-voice personas, estimate, not measured).
- Seller behaviour (research + tester persona Nadir, assumptions flagged there): product hunting comes in bursts (testing a new product, a new ad, a restock), volume roughly doubles before Ramadan and the Aïds; Nadir goes to El Eulma about every two weeks; mid seller 15-25 COD orders a day.
- Ramadan 2027 ≈ 8 Feb, Aïd el-Fitr ≈ 10 Mar (0001). Payments start in MVP weeks 9-12 (late Jan - late Feb 2027).
- Algerian week: Friday-Saturday weekend, work week starts Sunday.
- Business: 3 accounts, each 2 devices, 1 active at a time.

## Files to read
docs/decisions/0001-pricing.md · docs/decisions/0002-first-payment-and-guarantee.md · docs/review/package-final.md (§4, §6, §7, §8, Annex A) · docs/councils/2026-11-29-pricing/ (earlier reports)

## Output
Write your report to docs/councils/2026-11-29-limits-no-guarantee/NN-<member>.md in your usual format (رأيي / علاش / الأرقام / المخاطر / واش نحتاج / صوتي), Algerian Darija in Arabic script with technical terms in French/English, max 350 words. Give a full table of your numbers (4 plans × photo/name × week/month). Label estimates as estimates.
