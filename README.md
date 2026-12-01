# فريق Lguitou لـ Claude Code

هذا الملف فيه فريق كامل من 19 agent وجوج skills: `council` و`review-loop`. أي قرار في المشروع يدوز على الفريق، كل عضو يعطي رأيو والسبب، والمدير (head-manager) يقرر.

## التركيب
1. انسخ هذا المجلد كامل في جذر مشروع Lguitou: `.claude/`، `docs/`، `CLAUDE.md`.
2. افتح Claude Code في المجلد، واكتب `/agents` باش تشوف الفريق.
3. باش تدير اجتماع، اكتب مثلًا:
   - `/council واش نزيدو بوت تيليغرام للبحث قبل الإطلاق؟`
   - `/council full: نبداو بالإعلانات قبل البوابة 2 ولا لا؟`

## الفريق
| المجموعة | الأعضاء |
|---|---|
| القيادة | head-manager (يقرر)، product-manager |
| البزنس | cfo-comptable، juriste، market-researcher، customer-voice، growth-marketer، darija-copywriter |
| التصميم والبيانات | ui-ux-designer، data-analyst، support-ops |
| المختبر | algerian-seller-tester (نذير: يجرب كزبون جزائري، `/review-loop`) |
| التقنية | cto-architect، ingestion-engineer، search-ml-engineer، backend-dev، frontend-dev، devops-security، qa-tester |

## القواعد
- الـ veto: القانوني يوقف أي حاجة غير قانونية، المحاسب يوقف أي حاجة تخسرك في كل مشترك، الـ CTO يوقف أي حاجة ما تتبناش ولا ما تتسيرش بمطور واحد.
- أي قرار ما يرجعش، ولا يصرف دراهمك، يستنى موافقتك انت (Mounir).
- كل قرار يتكتب في `docs/decisions/`، والتقارير تاع كل عضو في `docs/councils/`.

## ملاحظة
customer-voice محاكاة، ماشي زبائن حقيقيين. والـ juriste والـ cfo-comptable يعطيو رأي مدروس، بصح ماشي استشارة رسمية: القرارات القانونية والضريبية الكبيرة لازم تأكدها مع محامي ولا محاسب.

## تشغيل المشروع

Bach tjerreb l'app f l PC (commandes w URL): [docs/RUN-LOCAL.md](docs/RUN-LOCAL.md).

المجلدات: `api/` (FastAPI وقاعدة البيانات)، `ingest/` (جمع البوستات)، `web/` (الواجهة، من بعد)، `infra/` (إعدادات السيرفر).

تستحق: Docker Desktop (يكون محلول) و Python 3.12. الأمر `make` ماشي لازم.

في Windows استعمل `py -3.12` (ماشي `python`)، باش ما يتخدمش إصدار آخر. تأكد بلي راه مثبت:

```powershell
py -3.12 --version
```

### أول مرة (PowerShell، في جذر المشروع)

1. انسخ ملف الإعدادات (مرة وحدة برك، باش ما تمسحش `.env` اللي عندك):
   ```powershell
   Copy-Item .env.example .env
   ```
2. افتح `.env` وعمّر `POSTGRES_PASSWORD` و `REDIS_PASSWORD` بحروف وأرقام برك. هذا الأمر يعطيك كلمة سر، دير وحدة لكل خانة:
   ```powershell
   py -3.12 -c "import secrets; print(secrets.token_hex(24))"
   ```
3. ثبّت وشغّل وجرّب: `install` ثم `up` ثم `test` (الأوامر في الجدول).

### الأوامر

| make | الأمر المباشر |
|---|---|
| `make install` | `py -3.12 -m venv .venv` ثم `.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` |
| `make up` | `docker compose up -d --wait` |
| `make down` | `docker compose down` |
| `make ps` | `docker compose ps` |
| `make logs` | `docker compose logs -f --tail=100` |
| `make test` | `.venv\Scripts\python.exe -m pytest` |
| `make migrate` | `.venv\Scripts\python.exe -m lguitou_api.db.migrate` |
| `make seed` | `.venv\Scripts\python.exe -m lguitou_api.db.seed` |
| `make api` | `.venv\Scripts\python.exe -m uvicorn lguitou_api.main:app --reload --host 127.0.0.1 --port 8000` |

بعد `make api` افتح http://127.0.0.1:8000/health.

### تنبيهات

- ترتيب قاعدة البيانات: `up` ثم `migrate` ثم `seed`. تقدر تعاودهم بلا مشكل.
- ما تبدلش ملف SQL تطبق من قبل في `api/lguitou_api/db/migrations`: زيد ملف جديد برقم أكبر.
- اختبارات قاعدة البيانات تتفوت (skip) في زوج حالات برك: PostgreSQL مطفي، ولا ما كانش `POSTGRES_PASSWORD` ولا `TEST_DATABASE_URL`. كلمة سر غالطة ولا مشكل آخر يخرج خطأ. تخدم غير على قاعدة اسمها يخلاص بـ `_test` (العادية `lguitou_test`) وتمسحها في كل اختبار.
- قبل ما تقول بلي كلش صحيح، شغّل الاختبارات بـ `REQUIRE_DB=1`: أي skip يولي خطأ. لازم 0 fail و 0 skip.
  ```powershell
  $env:REQUIRE_DB="1"; .venv\Scripts\python.exe -m pytest; Remove-Item Env:REQUIRE_DB
  ```
  بـ make: `make test REQUIRE_DB=1`.
- PostgreSQL و Redis محلولين غير على جهازك (`127.0.0.1`).
- إذا البور 5432 ولا 6379 مشغول، بدّل `POSTGRES_PORT` ولا `REDIS_PORT` في `.env`.
- اسم المستخدم وكلمة سر PostgreSQL يتسجلو في أول `up`. إذا بدلتهم في `.env` من بعد، القاعدة ما تتبدلش وحدها.
- `docker compose down -v` يمسح كل البيانات. ما تستعملوش إلا إذا كنت قاصد.
- `.env` فيه كلمات السر: ما تبعثو لحتى واحد وما تحطوش في git.

### جمع البوستات (collector)

يقرا الصفحات العامة `https://t.me/s/<channel>`، بلا حساب Telegram. القنوات الخاصة وروابط الدعوة مرفوضة.

تنبيه: الكود اللي يفهم الصفحة تجرب على 5 قنوات حقيقية (30/11/2026)، بصح المقارنة بالمتصفح ما زال ما تدارتش، وTelegram يقدر يبدل الصفحة. لهذا ابدا بالتجربة مع كل قناة جديدة. بدّل `USERNAME` باسم قناة عامة (بلا `@`). `--save-html` يقبل غير دوسي داخل `data`.

1. تجربة بلا قاعدة بيانات. تقرا صفحة وحدة، تسجلها، تطبع واش فهمت، وتنزل تصويرة وحدة للفحص (ما تتخزنش):
   ```powershell
   .venv\Scripts\python.exe -m lguitou_ingest --dry-run --channel USERNAME --save-html data\pages --test-photo
   ```
2. حل نفس الصفحة في المتصفح `https://t.me/s/USERNAME` وقارن: النص، التاريخ، عدد التصاور، الألبومات، البوستات المعدلة. إذا كاين `FAILED` ولا `WARNING` ولا `REFUSED`، خلي الملف `data\pages\USERNAME.html` باش نصلحو الكود.
3. بعد التصليح، عاود الفحص على الملف المسجل بلا إنترنت:
   ```powershell
   .venv\Scripts\python.exe -m lguitou_ingest --dry-run --channel USERNAME --html data\pages\USERNAME.html
   ```
4. كي تخرج النتيجة صحيحة: `up` ثم `migrate`، وزيد القنوات (حتى 5) واجمع:
   ```powershell
   .venv\Scripts\python.exe -m lguitou_ingest --add --channel USERNAME1 --channel USERNAME2
   ```
5. من بعد، هذا الأمر يقرا 5 قنوات نشطة (اللي ما تقراتش من مدة هي الأولى) ويكمل من آخر بوست:
   ```powershell
   .venv\Scripts\python.exe -m lguitou_ingest
   ```

- التصاور تتخزن في `data\images`. مجلد `data` ما يدخلش في git.
- الصفحات المسجلة تتمسح كي تفوت 7 أيام، وعينة البوستات كي تفوت 60 يوم. المسح يصرا كي تشغّل الـ collector (ما كاش مهمة تلقائية ضرك).
- عينة 30 بوست حقيقي للـ tests المحلية (تقرا `data\pages` وتكتب `data\sample\posts.jsonl`، وتطبع الأعداد برك):
  ```powershell
  .venv\Scripts\python.exe -m lguitou_ingest.sample --count 30
  ```
- ما يجمعش البوستات اللي فاتو 60 يوم (التطبيق ما يوريش عروض أقدم من هكا).
- Post li fat 60 j yetmsse7 mel DB m3a offres, tsawer (fichiers) w embeddings. L collector yedirha qbel kol qraya. Bach tchouf a3dad bla ma tmsse7:
  ```powershell
  .venv\Scripts\python.exe -m lguitou_ingest.retention --dry-run
  ```
- أول قراية لقناة تغطي 60 يوم كاملين (حتى 100 صفحة، تتبدل بـ `--backfill-pages`). إذا حبست في الوسط يطلع `backfill=pending`، وعاود شغّل نفس الأمر باش يكمل.
- تصويرة تفشل 5 مرات: يخليها ويكمل (`given_up=` في الملخص).
- النتيجة (exit code): `0` مليح، `1` كاين مشكل (اقرا الرسائل)، `2` الأمر غالط، `3` Telegram طلب منا نستناو.
- إذا طلعت `FLOOD`، ما تمسحش `data\collector_cooldown` وما تعاودش حتى يفوت الوقت.
- إذا طلعت `gap`، عاود بـ `--max-pages 20`.
- الأمر يخدم مرة وحدة ويحبس. Collecteur periodique (retention, collecte, extraction, index) kol 3 swaye3: `.venv\Scripts\python.exe -m lguitou_ingest.service`. Tafassil: [docs/RUN-LOCAL.md](docs/RUN-LOCAL.md).

### Extraction (post → offre)

```powershell
.venv\Scripts\python.exe -m lguitou_ingest.extract
```

- Tsawer bla texte: offre wa7da, champs ferghin, bla ta model. Bla texte bla tsawer: skipped.
- Post b texte: yro7 l model (Claude Haiku 5.5) ghir ila mol l qanat 3ta accord ktabi (`ai_consent_at`, chouf lta7t) w l post tnchar mba3d l'accord. Sinon yeb9a `pending`.
- L model ychouf ghir l texte l mghetti (bla tel, bla liens, bla @). L contact yetqra 3andna.
- Prix wela quantité li ma rahomch mktoubin f l post yewliw ferghin.
- Key: `LGUITOU_ANTHROPIC_API_KEY` f `.env`, m3a `LLM_BUDGET_USD` (obligatoire).
- `LEGAL_GATE=off` (défaut, décision 0007): kol post yetqra w yetchaf. Chart ta3 l'accord f fouq ytebbaq ghir b `LEGAL_GATE=on`.
- Prompt, tel wela texte ma yettab3ouch: ghir a3dad (posts, tokens, USD).

### Recherche taswira (pHash + CLIP)

`LEGAL_GATE=off` (défaut, décision 0007): tsawer ta3 kol qanat `active`/`paused` yet7sbou. B `LEGAL_GATE=on` (0005): ghir li 3andhom accord ktabi, w ghir posts mba3d l'accord (khtwa 2).

1. Poids CLIP: download b yed (Mounir yqarrar). Ma kach download automatique. Fi `.env`: `CLIP_WEIGHTS` (chemin ta3 l fichier) w `CLIP_WEIGHTS_SHA256`. SHA-256 b PowerShell: `Get-FileHash -Algorithm SHA256 CHEMIN`. Sajjel zada source w revision.
2. Ghir ila `LEGAL_GATE=on`: ba3d l'accord ktabi, sajlou f DB (ref = win rah l papier, bla smiya wla numéro):
   ```sql
   UPDATE channels SET ai_consent_at = now(), ai_consent_ref = 'dossier-001' WHERE username = 'USERNAME';
   ```
   Sa7b l'accord: `SET ai_consent_at = NULL`. Hadi (wela status `removed`) tmssa7 phash w embeddings ta3 dik l qanat.
3. Calcul (ykteb ghir a3dad):
   ```powershell
   .venv\Scripts\python.exe -m lguitou_api.search.index
   ```

4. Njem3ou offres ta3 nafs l produit (mba3d l'index): `.venv\Scripts\python.exe -m lguitou_api.search.cluster`. Seuils f `api/lguitou_api/search/settings.py` ma t3ayrouch.

Taswira li yeb3atha l client bach ya9leb ma tetkhzench.

Model wa7ed l kol (API b bzaf workers, index, eval): lanci process wa7ed w 7ott `EMBED_URL=http://127.0.0.1:8001` f `.env`. Ghir 3la 127.0.0.1, bla authentification.

```powershell
.venv\Scripts\python.exe -m lguitou_api.search.embed_server
```

Verification 3la data locale (API tetlanca wa7dha, ghir a3dad w wa9t): `py -3.12 -S scripts/venv_run.py scripts.verify_search`.

API (ghir f l machine, ma zal ma kach compte wla quota: ma tetnecherch):

- `POST /search/photo?left=&top=&width=&height=`: body = fichier taswira nichan (machi multipart). Crop b fractions (0..1).
- `GET /search/text?q=&wilaya=&category=&min_price=&max_price=&days=7|30`: recherche b smiya (3arbi, français, darija latinie).
- `GET /offers/{id}` · `GET /images/{key}` · docs: http://127.0.0.1:8000/docs

Recherche b smiya: mba3d `db.seed` (synonymes) w extraction, 3ammer les formes ta3 titres: `.venv\Scripts\python.exe -m lguitou_api.search.textindex`. Liste ta3 synonymes f `search/synonyms.py` bidaya bark (~50 groupe), lazem tetraja3 b yed.
