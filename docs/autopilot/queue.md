# Autopilot queue · لقيتو MVP
Claude يخدم من الفوق للتحت. كل طلب: يقرا CLAUDE.md وdocs/decisions، يخدم، يدير tests، يكتب سطر في docs/autopilot/log.md، ويحط [x].
STOP = وقّف واستنى Mounir (دراهم، شراء، حساب، نشر، إشهار، قانون).
[~] = مكتوب بصح مازال ما تجربش ولا ناقص: ما يتحسبش خالص. السبب في log.md.

## الأسبوع 1 · التحضير
- [x] 01. cto-architect + backend-dev: هيكل المشروع (monorepo: ingest/, api/, web/, infra/)، docker-compose (PostgreSQL 16 + pgvector + pg_trgm + unaccent، Redis)، Makefile، README تشغيل.
- [x] 02. backend-dev: schema SQL من docs/architecture.md + docs/search.md (channels, posts, offers, products, images, users, plans, subscriptions, entitlements, usage_counters تاع 0003) + migrations + seed.
- [~] 03. market-researcher: docs/channels/list.md فيها 50 قناة Telegram عامة للجملة في 4 فئات (بالرابط العام t.me/s/ وتاريخ آخر بوست). غير قنوات عامة.
- [~] 04. ingestion-engineer: collector يقرا t.me/s/<channel> (بلا حساب) لـ 5 قنوات، يحفظ البوستات والتصاور، tests.
- [x] 05. STOP: Telethon يحتاج حساب Telegram + api_id من Mounir. اكتب في log.md واش يلزم وكمّل 06.
- [x] 06. qa-tester: docs/eval/README.md: كيفاش نجمعو 200 تصويرة test (screenshots إعلانات) وملف labels.csv.

- [x] CHAPTER END · Week 1: full council on what was built + review-loop on screens, head-manager writes docs/decisions/ if needed. (المجلس تدار: docs/decisions/0004. review-loop ما ينطبقش، ما كاش شاشة. الأسبوع يبقى ناقص.)

## قبل المهمة 07 (قرار 0004) · بالترتيب
07-13 ما يبداو حتى تولي S0 خضرا (docs/decisions/0004-week1-chapter-end.md، «شروط البداية»).
- [x] W1-1. backend-dev: D2 (`REQUIRE_DB=1`، skip غير في connection refused، api وingest) وD3 (`py -3.12`). العيوب في docs/councils/2026-11-29-week1-chapter-end/06-qa-tester.md.
- [x] W1-2. ingestion-engineer: D1 + D5 (أول قراية تغطي 60 يوم، test بـ 59 يوم) وD4 (حد محاولات للتصويرة).
- [x] W1-3. STOP: Mounir يوصل لـ S0 (commit، Python 3.12، docker، migrate + seed مرتين، pytest بـ 0 fail و0 skip).
- [~] W1-4. ingestion-engineer: S1 (dry-run حتى 5 قنوات، تصليح parser، 30 بوست حقيقي في `/data/` برك). يستنى W1-3 وروابط القنوات.
- [x] W1-5. ingestion-engineer: تغطية التليفون والأسماء قبل الإرسال للـ LLM + test، وHTML يتمسح في 7 أيام.

## الأسابيع 2-4 · المحرك
Tertib (0005): 08, P60, 07, 10, 11 photo, 13, 09, 11 texte, 12.
- [x] P60. backend-dev: purge 60 j f DB (raw_posts, offers, tsawer, embeddings) + test + dry-run.
- [~] 07. ingestion-engineer: extraction بـ LLM صغير → JSON (اسم، سعر، وحدة، كمية دنيا، ولاية، تواصل) + tests على 30 بوست حقيقي. الـ API key من .env برك.
- [~] 08. search-ml-engineer: pHash + OpenCLIP ViT-B/32 CPU، embeddings في pgvector HNSW.
- [~] 09. search-ml-engineer: normalisation عربي/فرنسي/دارجة لاتينية + synonyms + bge-m3 + RRF (docs/search.md).
- [~] 10. search-ml-engineer: clustering نفس المنتج + 5 مستويات المشابهة.
- [~] 11. backend-dev: FastAPI endpoints: /search/photo (مع crop)، /search/text، /offers/{id}، /today.
- [~] 12. frontend-dev + ui-ux-designer: Next.js PWA RTL: صفحة البحث، النتائج، "وصل اليوم" (docs/review/package-final.md §4-5).
- [~] 13. qa-tester: سكريبت eval Gate 1 (top-5 ≥ 70% على 200 تصويرة). STOP إذا ما كاينش 200 تصويرة.

- [x] CHAPTER END · Engine / Gate 1: full council on what was built + review-loop on screens, head-manager writes docs/decisions/ if needed. (Council tdar: docs/decisions/0006. review-loop: 0 Blocker, 0 Major. **Gate 1 ma t9assch (0/200), chapitre yeb9a na9es.**)

> **BLOCKED (0006):** tasks 14-17 yet2ajlou, 07-13 yeb9aw [~]. Task 03 w W1-4 mahbousin: bla ay qraya mel t.me bla accord ktabi (veto juriste). Awel code ki tests Python yemchiw: docs/backlog.md B1.

## الأسابيع 5-6 · الحسابات والحدود
- [ ] 14. backend-dev: login Google + email، Telegram Login، device ID.
- [ ] 15. backend-dev: check_quota أسبوعي/شهري + burst limit في Redis (0003) + tests لكل قاعدة.
- [ ] 16. frontend-dev: العداد، الحائطين، أسبوع التجربة 7 أيام، المحفوظات، أزرار WhatsApp/Telegram.
- [ ] 17. backend-dev: Meta Pixel + CAPI بعد consent برك. STOP قبل ما تحط Pixel ID حقيقي.

- [ ] CHAPTER END · Accounts & limits: full council on what was built + review-loop on screens, head-manager writes docs/decisions/ if needed.

## الأسابيع 7-8 · Beta
- [ ] 18. data-analyst: dashboard (بحوث بلا نتيجة، retention، top-5).
- [ ] 19. devops-security: VPS deploy scripts، backups، HTTPS. STOP قبل أي شراء server/domain.
- [ ] 20. review-loop على الواجهة كاملة حتى 0 Blocker / 0 Major.

- [ ] CHAPTER END · Beta / Gate 2: full council on what was built + review-loop on screens, head-manager writes docs/decisions/ if needed.

## الأسابيع 9-12 · الخلاص والإطلاق
- [ ] 21. backend-dev + frontend-dev: صفحة الأسعار والخلاص (package-final §6-§9)، admin تفعيل 30/90، عداد المؤسسين.
- [ ] 22. backend-dev: تنبيهات Telegram bot + مقارنة الأسعار.
- [ ] 23. juriste: CGU، mentions légales، الخصوصية (drafts، [LAWYER]).
- [ ] CHAPTER END · Launch / Gate 3: full council.
- [ ] 24. STOP: الإطلاق والإشهار يحتاجو Mounir.
