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
