# Telegram channels list (task 03)

Date: 2026-11-29. Status: **NOT DONE. Verified 0 / 50. Gap 50.**

Cause: WebSearch and WebFetch permissions not granted in this run (3 searches refused; 1 fetch, of hnaya.me, refused). No t.me/s page was opened. No username, date or count is listed. Repo grep for t.me links and @handles found no wholesale channel.

## Categories (estimate: no sales data per category yet)

| # | Category | Why (one line) |
|---|---|---|
| 1 | دار ومطبخ (home, kitchen) | Estimate: small demo-friendly products, suited to ad-driven COD. |
| 2 | تجميل وعناية (beauty, care) | Estimate: frequent in social ads and Instagram boutiques; check legal exposure of offers with juriste. |
| 3 | إكسسوارات تليفون وإلكترونيك | Estimate: low unit price, high offer turnover, good test for photo search. |
| 4 | لبسة وأحذية (clothing, shoes) | Estimate: core of boutiques; variants (size, colour) stress extraction. |

Source of the category names: onboarding screen in `docs/review/package-final.md` (أطفال and أخرى left out). Revisit after "searches with no result" data.

## Verified channels (opened on t.me/s, posts seen)

| Username | Link | Category | Wilaya (published) | Latest post | Checked | Photos + prices (yes/partial/no) | Subscribers | Top 5 |
|---|---|---|---|---|---|---|---|---|

0 rows. Count per category: دار ومطبخ 0 · تجميل 0 · إكسسوارات/إلكترونيك 0 · لبسة 0.

## Top 5 for collector test

None. Criteria, all required: post in last 7 days (on or after 2026-11-22), t.me/s preview shows posts, posts carry photo + price.

Post format notes to record per top-5 channel: price spelling (دج, DA, "في الخاص"), unit and min quantity, albums vs single photo, text in caption vs separate message, phone/wilaya per post or only in channel description, reposts/forwards.

## غير متأكد منها

| Candidate | Where seen | Why unverified |
|---|---|---|

0 rows.

## How to find them

Search queries (Google or similar; not run today, yield unknown):

- `site:t.me/s جملة الجزائر`
- `site:t.me/s "سعر الجملة" دج`
- `site:t.me/s grossiste Algérie "DA"`
- `site:t.me/s grossiste El Eulma`
- `site:t.me/s جملة العلمة أواني`
- `site:t.me/s grossiste cosmétique Alger gros`
- `site:t.me/s جملة مواد التجميل الجزائر`
- `site:t.me/s grossiste accessoires téléphone Algérie`
- `site:t.me/s جملة اكسسوارات الهاتف الحميز`
- `site:t.me/s جملة ملابس الجزائر`
- `"t.me" "grossiste" "Algérie" telegram`

Other methods:

1. Telegram app global search: جملة · الجملة · grossiste · gros dz · العلمة · الحميز, alone and with a category word. Keep only channels with a public username.
2. Facebook groups, query "grossiste [produit] Algérie" (method cited in DZBuild, 2026-05-26, https://dzbuild.com/blog/local-dropshipping-algeria): collect public t.me links posted by wholesalers.
3. TikTok / Instagram wholesaler bios and videos: public Telegram link.
4. Snowball: in each verified channel, follow "forwarded from" names, @mentions and public links.
5. Ask wholesalers or sellers Mounir knows for their public channel link.

Exclude: private invite links (t.me/+...), groups needing a join, personal accounts.

## Verification per channel

1. Open `https://t.me/s/<username>`. No posts shown (redirect to profile page) = preview "no"; keep out of verified table.
2. Record latest post date, wilaya only if published, subscriber count only if shown, photo + price status.
3. Confirm Algerian and wholesale from the page itself.
4. Fill the row with the check date.

## To finish this task

Allow WebFetch (domain t.me) and WebSearch, then rerun task 03. Alternative: Mounir pastes candidate public links, agent verifies them (still needs WebFetch). Task 04 needs 5 verified channels first.
