# CTO · Weekly/monthly limits · 2026-11-29

## 1. رأيي
نخدمو بزوج counters برك لكل plan: أسبوع + فترة 30 يوم. الـ cost ما يتبدّلش (~0.002 DA للبحث، حتى 0.05 DA تاع CFO تبقى أقل من 150 DA في الشهر لـ Business). الـ caps هنا باش نحميو القيمة، ماشي الفاتورة. أما الـ scraping نوقفوه بـ rate limit مخفي، ماشي بالـ quota.

## 2. علاش
- الـ weekly cap فيه 2.5 تاع الـ monthly تقريباً، باش اللي عندو burst (منتوج جديد، restock، قبل رمضان) يقدر يحرق نص الشهر في أسبوع واحد، وما يقدرش يحرقو كامل.
- Reset ثابت نهار الأحد 00:00 Africa/Algiers (UTC+1، ما كاينش DST). يتفهم ساهل ("كل أحد يتجدد")، ويجي مع بداية أسبوع الخدمة، والكود تاعو سطر واحد. الـ rolling 7 أيام يخلّي الناس يحسبو وما يفهموش.
- الشهر في paid هو 30 يوم من الـ activation (`period_start` يتحط كي الـ admin يفعّل). في free هو 30 يوم من التسجيل وتتعاود الدورة وحدها. ما نستعملوش calendar month.
- الـ 90 يوم = ثلاث فترات تاع 30 يوم، كل وحدة بالـ cap تاعها. ما نديروش pool تاع 90 يوم، باش واحد ما يكملهاش في 10 أيام.
- ما كاينش rollover. اللي ما تستعملوش يروح، والـ CGU تقولها بوضوح.
- البحث اللي ما يجيب حتى offer أو يجيب غير offers فاتو 30 يوم ما يتحسبش (`counted=false`).

## 3. الأرقام (تقدير، نعاودو نشوفوها في يوم 60 بالـ data)
| Plan | Photo/أسبوع | Photo/30 يوم | Name/أسبوع | Name/30 يوم |
|---|---|---|---|---|
| Free | 15 | 40 | 30 | 80 |
| Débutant 990 | 120 | 300 | 400 | 1 000 |
| Pro 1 490 | 500 | 1 500 | 1 500 | 4 000 |
| Business 3 900 (لكل account) | 1 000 | 3 000 | 3 000 | 8 000 |

الـ burst limit المخفي (sliding window في Redis، يرجّع 429 مع "عاود بعد دقيقة" وما يتحسبش):
- لكل account أو device: photo 10 في الدقيقة و 120 في الساعة، name 30 في الدقيقة و 300 في الساعة.
- لكل IP: 60 في الدقيقة و 600 في الساعة، photo و name مع بعض (الـ mobile NAT يجمع بزاف الناس في IP واحد، ولهذا الحد واسع).
- ما فوق 5 صفحات في كل بحث، وكل 3 مرات يضرب الـ limit في 24 ساعة نبعثو alert للـ admin.
البائع العادي يدير 1 حتى 3 بحوث في الدقيقة، يعني ما يوصلش لهذا الحد.

## 4. المخاطر
- Free مع D4: واحد يفتح بزاف تاع accounts free. الحل Telegram Login + device ID + 1 free لكل device.
- بلا guarantee، أي خطأ في الـ counter يولّي شكوى. نزيدو صفحة "الاستهلاك" فيها الأرقام المتبقية وتاريخ الـ reset.
- الجهد: يوم ونص (migration + check_quota + Redis limiter + UI).

## 5. واش نحتاج
CFO يصادق على الأرقام. Legal يكتب جملة "no rollover / no refund" في الـ CGU. Product يكتب النص تاع 429.

```sql
ALTER TABLE usage_counters
  ADD COLUMN kind text CHECK (kind IN ('photo','name')),
  ADD COLUMN week_start date,    -- Sunday, Africa/Algiers
  ADD COLUMN week_count int DEFAULT 0,
  ADD COLUMN period_start timestamptz, -- activation / signup + 30d*n
  ADD COLUMN period_count int DEFAULT 0;
-- PK (account_id, kind)

-- check_quota(acc, kind): one atomic UPDATE
UPDATE usage_counters u SET
  week_count  = CASE WHEN u.week_start = :wk THEN u.week_count+1 ELSE 1 END,
  week_start  = :wk,
  period_count= CASE WHEN u.period_start = :ps THEN u.period_count+1 ELSE 1 END,
  period_start= :ps
FROM entitlements e
WHERE u.account_id=:acc AND u.kind=:kind AND e.plan_id=:plan AND e.kind=:kind
  AND (CASE WHEN u.week_start=:wk THEN u.week_count ELSE 0 END) < e.week_cap
  AND (CASE WHEN u.period_start=:ps THEN u.period_count ELSE 0 END) < e.month_cap
RETURNING week_count, period_count;  -- 0 rows = quota hit
-- :wk = date_trunc('week', now() AT TIME ZONE 'Africa/Algiers' + 1 day) - 1 day
-- :ps = start + floor((now()-start)/30d)*30d
-- counted only after results: refund (-1) if 0 offers or all > 30 days
```

## 6. صوتي
موافق بشروط: الأرقام فيها تقدير ونعاودو نشوفوها في يوم 60، والـ burst limit لازم يكون جاهز قبل ما يبداو الخلاص.
