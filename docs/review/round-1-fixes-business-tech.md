# Round 1 · Fixes · business + tech (cfo-comptable, growth-marketer, cto-architect) · 2026-11-29

Scope: plans/limits presentation (R1-02, R1-05, R1-07, R1-08, R1-09, R1-11, R1-06), catalogue coverage claim (the "X قناة · Y عرض" line), page weight / performance budget, and Minors in our domain (R1-12, plus some "ما نقدرش نحكم" points). Copy owner (darija-copywriter) can polish the Darija wording, but the plan names and numbers in the cells below are fixed.
Rule followed: no recorded price or limit in 0001 is changed. Anything that touches 0001 goes in section C as a proposal for the council.
Scripts: `/home/claude/calc/r1_default.py`, `/home/claude/calc/r1_cov_perf.py`. Every number is an estimate built on 0001's assumptions unless it carries a source.

## A. Fixes (table)

| # | Decision | Exact change | Where in the package |
|---|---|---|---|
| R1-05 | Accepted. Fix it now without touching the 0001 default, and send the default rule to the council (C1) | Wall text becomes: «كملت البحوث المجانية تاع اليوم. ترجع غدوة في 00:00، ولا خذ خطة بداية: 990 دج لـ 30 يوم، ولا 2 590 دج لـ 90 يوم.» The button «نشوف الأسعار» opens the pricing page with **Débutant** highlighted (not Pro). The 90-day default stays, so the price the wall named is visible and preselected. Summary screen (§8.2) always shows both durations side by side with the per-month price: «30 يوم: 990 دج · 90 يوم: 2 590 دج (863 دج للشهر)». The pricing table shows the 30-day row first, and the 90-day row keeps the "مختارة" mark | §6, §7 table row order, §8.1-8.2 |
| R1-09 | Accepted (0001 already says this, the package left it out) | Row «أجهزة» becomes «الأجهزة»: مجاني «جهاز واحد» · بداية «جهاز واحد» · برو «جهازين، واحد برك يخدم في نفس الوقت» · بزنس «3 حسابات، كل حساب جهازين، واحد يخدم في نفس الوقت». Under the table: «تبدّل جهاز مرة وحدة في السمانة. الحساب ما يتقسمش (CGU).» | §7 table + note under the table |
| R1-09 (same gap) | Accepted. 0001 limits that were missing from the package | New row «المحفوظات»: 10 · 50 · 500 · 500 لكل حساب. Write «500», never «بلا حد»: 0001 puts fair use at 500, and an "unlimited" claim with a hidden cap is misleading | §7 table |
| R1-08 (limits wording) | Accepted for the cells we own | «بلا حد معقول» → «استعمال عادي (شوف الشروط)», until the council sets a number (C3). «live + فلاتر» → «يتحدث كل 10 دقايق تقريباً + فلتر بالفئة، الولاية، السعر». This is the honest claim: the collector polls about every 10 min (architecture.md), so we don't say "live". «كامل (كل صباح)» → «كامل، يتحدث مرة كل صباح». «export CSV» → «تحميل العروض في ملف Excel (CSV)». «300 لكل حساب» stays. Add under Business: «1 300 دج للحساب» (3 900 ÷ 3) | §7 table |
| R1-07 | Accepted | Row «تاريخ السعر» → «كيفاش تبدّل السعر (historique)»: ✗ · ✗ · «آخر 90 يوم» · «من النهار الأول» | §7 table |
| R1-02 (plans side) | Accepted. Rule: every feature claim names its plan, or it gets cut | Ad A: cut «ولا حاجة قريبة ليها» and put in «ولا موديلات قريبة (في برو)». Ad B is about comparison, a Débutant feature, so the text ends «المقارنة والأرخص في الأول: من خطة بداية، 990 دج». «علاش لقيتو»: «المقارنة بين الجملاجية (من بداية)» · «منتجات مشابهة كي ما نلقاوش نفس المنتج (برو)». §4.5 stays as written. Growth rule: no ad promises a paid feature next to the word "مجاني" | §1 A and B, §2 «علاش لقيتو» |
| R1-01 (growth input) | Agree it's Major. Final wording is the copywriter's | Lead order for both ads and the landing page above the fold: 1) «نيمرو الجملاجي باطل حتى في المجاني» 2) «5 بحوث بالتصويرة كل نهار». Don't lead with the 5, because the competitor offers 20 (R6). The line is true on the landing page (§7 note), which satisfies the ad-claim rule | §1, §2 |
| R1-11 | Accepted. CTO defines the "best 3" that 0001 left open | Free shows the 3 offers **closest to your photo** (highest tier, then the most recent). Line above Free results: «هادو أقرب 3 عروض للتصويرة تاعك، ماشي بالضرورة الأرخص. الترتيب من الأرخص في خطة بداية فما فوق.» Sorting by price stays paid. This is a definition, not a new limit | §4.5 |
| R1-06 | Accepted. 0.5 dev day (usage_counters already exists) | Next to the camera button: «باقيلك X بحوث بالتصويرة اليوم». Counting rule (entitlement design, CTO): a search counts only when results are shown (tiers 1-4). "ما لقيناهوش" (tier 5), failed uploads and timeouts don't count. That costs us ~0.002 DA and gives scrapers nothing. Add to §4: «البحث اللي ما لقى والو ما ينحسبش» | §4, §6 |
| R1-12 | Accepted. 0.5 day, the data is already extracted (`variants jsonb`) | When the post lists them, the card shows «المقاسات: …» and «الألوان: …» on one line, cut after 2 lines with «+ المزيد». When the post doesn't list them, show nothing (no guessing) | §4.4 card |
| Can't judge: units | Rule written so "cheapest first" is honest | Cheapest first uses **price per piece** when the pack size is known (دزينة = 12, كرطونة with a count in the post). If the count is unknown, the card shows «بالكرطونة (العدد ما مكتوبش)» and goes after the per-piece offers | §4.4 + §7 note |
| Can't judge: no price | Rule | NULL price → «السعر في الخاص» on the card, placed last in cheapest-first | §4.4 |
| Can't judge: old offers | Rule | Results show only offers from the last 30 days by default (filter 7/30 days, search.md). An older offer appears only if nothing newer exists, with «عرض قديم (قبل X يوم)» in orange | §4.4 |
| Can't judge: early renewal | Rule (needed for C1) | «تجدد قبل الوقت؟ الأيام تتزاد على تاريخ النهاية، ما تضيعش حتى نهار.» Code: `ends_at = max(now, ends_at) + duration` | §9 |
| Coverage claim (the "X · Y" line) | Changed. Count only what's live and win on freshness, not on volume | Line under the button: «X جملاجي نشرو عروض في آخر 30 يوم · Y عرض جديد اليوم · آخر تحديث قبل Z دقيقة». Definitions (SQL, CTO): X = distinct wholesalers with ≥1 active offer whose posted_at is under 30 days old (count wholesalers, not channels). Y = distinct (wholesaler, product) first seen today after repost dedup. Z = now minus the last successful ingest. **The X/Y line shows only when X ≥ 200 and Y ≥ 300.** Below that it reads «نزيدو جملاجية كل سمانة · اقترح قناة». Never put lifetime totals or expired offers in the count. Never compare with the competitor's numbers on a page or in an ad (juriste checks comparative advertising first). FAQ: «قداه من جملاجي عندكم؟ X نشطين في آخر 30 يوم. نحسبو غير العروض الحية.» | §2, FAQ |
| Coverage gate before paid ads | New launch gate (Gate 2.5), owned by growth + CTO. It is not a price or limit | Meta/TikTok ads don't start until **all** of these hold: (1) a hit test on 200 fresh competitor-ad screenshots taken from the DZ Meta Ad Library in the 4 launch categories gives tier 1-2 ≥ 60%; (2) beta zero-result rate (tier 5) < 15% (mvp-plan); (3) X ≥ 200 active wholesalers and ≥ 2 000 active offers in each launch category; (4) Y ≥ 300 per day on 7-day average. The measured hit test outranks the counts. If (1) holds but the count doesn't, ads may run on that category only | mvp-plan Gate 2 → 3; marketing/campaigns.md |
| Performance (tester couldn't judge) | New package section §12 «الوزن والسرعة» with numbers the tester can check on a build | See section D. In customer words: «الصفحة الأولى أقل من نص ميغا · الفيديو ما يبداش وحدو · بحث بالتصويرة ≈ 0.2 ميغا ≈ 0.02 دج من الكونيكسيون · أول 3 نتائج في أقل من 3 ثواني على 4G عادية». The page publishes these lines only after a measurement on a Galaxy A15 confirms them | new §12; §2 video |
| R1-04 (money side only, input for support-ops) | CFO rule | Paid twice → «نزيدولك المدة، ولا نرجعولك الزوج في 48 ساعة، انت تختار». Paid after 23:00 → activation the next day before 09:00, and the days count from activation. Every refund and duplicate goes into the revenue log (date, LGT number, amount, reason) | §8 FAQ (support-ops writes it) |

## B. R1-05 numbers: 90 days default vs "30 first / 90 on renewal"

Assumptions: 0001 mix (30% / 55% / 15%), 0001 prices, 40 new payers/month (1 000 sign-ups × 4%, 0001's daily-limit scenario), renewal 85% after a 30-day term (0001's 15% churn), 70% after a 90-day term (estimate; sensitivity 61%-80%), 5% of first payments refunded in the 3 days (estimate; 0001 alarm at 10%), 5 min per manual payment check (0001). Shares choosing 90 days (estimates): A = 40% everywhere (0001), B = 15% on the first payment and 50% on renewal, C = 15% everywhere.
Formula: 30-day cohorts in steps; cash = Σ payments × mixed price (30 d = 1 701.5 DA, 90 d = 4 415 DA); hours = payments × 5/60.

| Scenario | 6-month cash | 12-month cash | Active at m12 | Checks m12 (h/month) | Refunds 12 mo |
|---|---|---|---|---|---|
| A · 90 default always (0001) | 1 248 359 | 3 468 569 | 259 | 12.6 | 66 886 |
| B · 30 first / 90 renewal | 1 237 371 | 3 455 401 | 258 | 12.5 | 50 605 |
| C · 30 default always | 1 150 316 | 3 259 382 | 237 | 15.7 | 50 605 |

- B matches A with **+0.4% more first payments** (range +0.0 to +0.8% over r90 61-80%), or +0.9% on a 6-month horizon. If the wall-to-2 590 jump scares off even 1 Anis in 100, B wins.
- Average first ticket: A 2 787 DA, B 2 109 DA. Refund exposure per refund drops by 24%, and refunds drop by 16 000 DA a year.
- Cash on the first payment: a 30-day ticket covers 57% of CAC 3 000, a 90-day ticket covers 147%. That's the one real cost of B: payback moves later on first-time payers. It doesn't put us at a loss per user: LTV ≈ 10 300 DA, LTV/CAC ≈ 3.4.
- Workload: the 10 h/week alarm (0001) arrives at ~709 subscribers with A versus ~578 for a permanent 15% share on 90 days (C). B gets back to A's level from the second payment on (~736 at a 44% share).
- Verdict (CFO + growth): a 90-day default isn't right for a **first** payment. C loses ~6% of yearly cash and adds workload, so don't do C. B costs almost nothing and removes the "trick" feeling.

## C. Proposals for the council (they touch 0001, so we don't edit them here)

| # | Proposal | Reason | Votes |
|---|---|---|---|
| C1 | Replace «في صفحة الدفع، 90 يوم يكون الاختيار الأول (default)» with: **first payment → 30 days preselected; renewal (reminder message and renewal page) → 90 days preselected, with the per-month price shown**. Test the change for 30 days and measure first-payment conversion and the 90-day share at renewal | Section B: equal revenue at +0.4% conversion, lower refund risk, closes R1-05 for good, and 0001's goal of "more cash upfront + fewer checks" is kept from renewal on | CFO yes · growth yes · CTO yes (0.5 day: a flag on the payment page based on `subscriptions` count) |
| C2 | Allow a deep link from the wall (`?plan=debutant&d=30`) that preselects exactly what the wall named, if the council rejects C1 | It's the tester's first option. It goes against the 0001 default, so it can't be done here | yes, as plan B |
| C3 | Set a number for "fair use" on Business name search (proposal: 1 000/day per account) | The CTO needs a number to code, and the customer needs to read one (R1-08) | CTO yes · CFO yes (cost ≈ 10 DA/day per account at 0.01 DA per search) |

## D. Performance budget (new package §12, checkable on a build)

Test profile: Galaxy A15 4/128 (research R1), Chrome, Lighthouse mobile "Slow 4G" (1.6 Mbps down / 750 kbps up / 150 ms RTT), cold cache. Data price: Mobilis 1 000 DA/10 GB = 0.098 DA/MB (mobilis.dz, research R1).

| Item | Budget | How to check |
|---|---|---|
| Landing page, first load (HTML+CSS+JS+fonts+poster) | ≤ 450 KB transferred, JS ≤ 170 KB gzip, Arabic font subset ≤ 40 KB woff2 | DevTools Network "transferred" |
| Video 15 s | Doesn't autoplay. Poster ≤ 30 KB. Loads only on tap: 540p, 600 kbps + 64 kbps audio ≈ 1.2 MB | Network: 0 bytes of video before the tap |
| LCP / CLS / INP | ≤ 2.5 s / ≤ 0.1 / ≤ 200 ms | Lighthouse mobile |
| Photo search upload | Crop resized on the phone to ≤ 512 px WebP, ≤ 60 KB (≈ 0.64 s up) | Network request size |
| Results | 320 px thumbnails ≤ 25 KB (not the 1 024 px stored copy). Server p95 ≤ 800 ms (architecture.md). First 3 cards visible ≤ 3 s (calc: 2.3 s Free; a 10-card paid page ≈ 3.2 s for all cards, so cards 4+ load lazily) | Stopwatch from tap to the 3rd card, 10 runs, median |
| Data cost | Landing + 5 free searches ≈ 1.2 MB ≈ 0.12 DA | Network total |
| PWA cache | ≤ 1 MB | Application → Storage |

CTO change: generate a 320 px thumbnail at ingest (≈ 1.1 GB/month extra on R2, cost negligible). Search photos are still never stored.

## E. Why the coverage threshold is 200 (calc)
P(found) = 1 − (1 − c)^k, where c = our share of active wholesalers and the universe is ≥ 830 (the competitor's own claim, unverified, so a lower bound). For a 60% hit rate: if a trending product sits at 3 wholesalers we need 218, at 5 we need 139, at 8 we need 90. So we start at 200 and let the measured hit test decide.
Why it matters for ads (conversion assumed proportional to hit rate, estimate): hit 60% → CAC ≈ 3 000, LTV/CAC 3.4 · hit 45% → 4 000, 2.6 · hit 30% → 6 000, 1.7, payback 3.9 months. Ads launched on thin coverage burn the test budget (30 000 DA) and teach Meta the wrong audience.

The competitor's "460 000 products" has an unknown definition and is probably cumulative. We don't compete on that number. We compete on "live, dated, with the free number".
