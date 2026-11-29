# 06 · qa-tester · Week 1 chapter end · 2026-11-29

## Council

**رأيي:** Week 1 يتغلق "مكتوب، ما تأكدش"، ماشي "done". ما كاين حتى release جاهز. بالقراية ما لقيتش عيب أكيد يطيح install ولا migrate ولا seed ولا pytest. هذا ماشي نجاح.

**علاش:** 0 test تشغل، SQL ما تطبقش، صفحة t.me حقيقية ما تشافتش. تبديل 60 يوم ما يكسرش tests، بصح القراية الأولى توقف في 5 صفحات.

**الأرقام:** tests 0 تشغلو · قنوات 0/50 · collector 0/5 · تصاور 0/200 · عيوب: 0 high، 4 medium، 4 low.

**نقطة C:** موافق على 300: 200 gate + 40 negatives + 60 dev. بلا dev نضبطو العتبات على test والنتيجة تكذب. بلا negatives ما نقيسوش "لقيناه" الغالطة. الترتيب: 60 dev هوما الأولين، قيس الوقت على 20 (25 حتى 70 ساعة، تقدير). 200 تبقى مقام Gate 1. الحفظ والموافقة الشفوية: قرار juriste.

**المخاطر:** pytest أخضر وtests تاع DB كامل skip. نسخ PyPI والـ images من الذاكرة (ما تأكدتش). index ناقص بلا ما نفيقو.

**واش نحتاج (قبل task 07):**
1. Python 3.12، ثم install, up, migrate, seed, pytest: 0 fail و0 skip.
2. dry-run على 5 قنوات حقيقية ومقارنة بالمتصفح.
3. تصليح D1 قبل أول جمع.
4. موافقة Mounir على قواعد eval.

**صوتي:** موافق بشروط.

## Defects (static review, nothing reproduced; no screenshot or device)

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| D1 | Medium | `ingest/lguitou_ingest/collector.py:23`, `:282-293`, `:178` | First read stops at 5 pages although window is now 60 days. Cursor jumps to newest id, so later runs (even with `--max-pages 20`) never backfill. Run exits 1. Page size on t.me unverified. | Higher page limit when `last_message_id == 0` (or stored backfill cursor); test it. Manual workaround: reset cursor to 0, rerun with `--max-pages 50`. |
| D2 | Medium | `api/tests/conftest.py:31-33`, `:61-64`; `ingest/tests/conftest.py:171-173`, `:190`, `:204-207` | DB tests skip when password unset, server down, password wrong (reported as "not reachable") or `lguitou_api` not importable. pytest stays green with SQL untested. | `REQUIRE_DB=1` turns skip into fail; skip only on connection refused. Sign-off needs 0 skipped. |
| D3 | Medium (conditional, unverified) | `Makefile:5`, `:21`; `README.md:51`; `api/pyproject.toml:9`, `:13` | venv uses whatever `python` is. On 3.14 or later, `psycopg-binary==3.2.9` may have no wheel, so pip install fails. Installed version not checked. | Windows: `py -3.12 -m venv .venv`, or bump pin after checking PyPI. |
| D4 | Medium | `ingest/lguitou_ingest/collector.py:276-286` | One permanently failing photo pins the cursor below its post. Once more than 5 pages are newer, every run is incomplete, keeps the old cursor, reports gap, exits 1, until someone raises `--max-pages`. 60-day window makes it last longer. | Give up on a photo after N attempts; do not pin the cursor forever. |
| D5 | Low | `ingest/tests/test_collector_db.py:181-188`; `ingest/tests/test_collector.py:15` | 60-day change not guarded: the test (61 days old vs fresh) also passes with 14. | Add a 59-day post that must be collected. |
| D6 | Low | `ingest/lguitou_ingest/db.py:137` | Photo-only edit: hash unchanged, so `raw_posts.is_edited` stays false. | Update `is_edited` when images change (`db.py:232-238`). |
| D7 | Low (depends on real CDN URLs) | `ingest/lguitou_ingest/collector.py:149-150` | If CDN URLs rotate, photos of edited posts are downloaded again on every read. | Check on real pages; compare a stable URL part. |
| D8 | Low | `docs/eval/README.md:39-46` vs `api/lguitou_api/db/seed.py:31-36` | Eval uses 4 categories, DB seeds 6; no mapping (open point F). | Record the mapping with the F decision. |

## Checked by reading, no defect found
Migrations 0001-0004, `migrate.py`, `seed.py`, `db.py` SQL, `parser.py` against the synthetic fixture, test expectations in `api/tests` and `ingest/tests`, 60-day test. Not proof: PostgreSQL behaviour, PyPI pins, Docker image tags and real t.me markup are unverified.

QA gaps: `docs/specs/`, root `tests/` and `docs/release-checklist.md` do not exist yet.
