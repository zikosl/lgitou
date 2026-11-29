# CTO · CE-W1 · 2026-11-29

**رأيي:** Week 1 تتسكر "partial". 07+ بعد env green برك. Skeleton بسيط، unverified. بلا veto.

**علاش**
- 0 tests، 0 commits. DB tests تدير skip بلا Postgres: green كاذب.
- Parser من الذاكرة.
- من قراية code: photo تفشل ديما تحبس cursor؛ فوق 5 pages يولي gap. لازم retry cap.
- ناقص scheduler وpurge تاع removal.

**ترتيب Mounir**
1. commit (+ private remote).
2. Docker، `.env`، install، up، test (0 fail/skip)، migrate+seed مرتين.
3. dry-run قناة، ثم 5.
4. 15 قناة، 30 post.
5. API key بـ spend cap.
6. Photos بالتوازي. Telethon وserver من بعد.

**D:** 60 يوم، flag فوق 30؛ نصلحو "14" في ingestion-engineer.
**E:** كل table مع feature تاعها؛ removal/events قبل beta. Sessions في Postgres، OTP في Redis. Upgrade عند renewal برك. Extension تدخل period 30 جديدة (weekly يحدها).
**F:** DB تخلي 6؛ sourcing/eval 4.
**G:** key بعد 30 post.

**الأرقام (estimate)**
| شغل | أيام |
|---|---|
| unblock+fixes | 2-4 |
| 07 | 2-3 |
| 08+10 | 5-6 |
| 09+11 | 6-8 |
| 12+13 | 6-8 |

07-13: 19-25 يوم مقابل 15. LLM ≈ $0.0016/post؛ 500/يوم ≈ $24/شهر (أسعار unverified).

**المخاطر:** scope. نأجلو bge-m3، multilingual CLIP، "وصل اليوم"؛ 08 قبل 09. يبقى ≈16-21: Gate 1 يقدر يتأخر أسبوع.

**واش نحتاج:** Mounir (permissions، links، key)؛ juriste (B، C، data map)؛ CFO (upgrade، extension).

**صوتي: موافق بشروط**
1. commit + env green قبل 07.
2. 5 قنوات حقيقية صحيحة + retry cap.
3. قص scope الفوق.
