# Autopilot queue · لقيتو MVP
Claude يخدم من الفوق للتحت. كل طلب: يقرا CLAUDE.md وdocs/decisions، يخدم، يدير tests، يكتب سطر في docs/autopilot/log.md، ويحط [x].
STOP = وقّف واستنى Mounir (دراهم، شراء، حساب، نشر، إشهار، قانون).
[~] = مكتوب بصح مازال ما تجربش ولا ناقص: ما يتحسبش خالص. السبب في log.md.

## الأسبوع 1 · التحضير
- [x] 01. cto-architect + backend-dev: هيكل المشروع (monorepo: ingest/, api/, web/, infra/)، docker-compose (PostgreSQL 16 + pgvector + pg_trgm + unaccent، Redis)، Makefile، README تشغيل.
- [x] 02. backend-dev: schema SQL من docs/architecture.md + docs/search.md (channels, posts, offers, products, images, users, plans, subscriptions, entitlements, usage_counters تاع 0003) + migrations + seed.
- [~] 03. market-researcher: docs/channels/list.md فيها 50 قناة Telegram عامة للجملة في 4 فئات (بالرابط العام t.me/s/ وتاريخ آخر بوست). غير قنوات عامة.
- [x] 04. ingestion-engineer: collector يقرا t.me/s/<channel> (بلا حساب) لـ 5 قنوات، يحفظ البوستات والتصاور، tests.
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
- [x] 08. search-ml-engineer: pHash + OpenCLIP ViT-B/32 CPU، embeddings في pgvector HNSW.
- [~] 09. search-ml-engineer: normalisation عربي/فرنسي/دارجة لاتينية + synonyms + bge-m3 + RRF (docs/search.md).
- [~] 10. search-ml-engineer: clustering نفس المنتج + 5 مستويات المشابهة.
- [~] 11. backend-dev: FastAPI endpoints: /search/photo (مع crop)، /search/text، /offers/{id}، /today.
- [~] 12. frontend-dev + ui-ux-designer: Next.js PWA RTL: صفحة البحث، النتائج، "وصل اليوم" (docs/review/package-final.md §4-5).
- [~] 13. qa-tester: سكريبت eval Gate 1 (top-5 ≥ 70% على 200 تصويرة). STOP إذا ما كاينش 200 تصويرة.

- [x] CHAPTER END · Engine / Gate 1: full council on what was built + review-loop on screens, head-manager writes docs/decisions/ if needed. (Council tdar: docs/decisions/0006. review-loop: 0 Blocker, 0 Major. **Gate 1 ma t9assch (0/200), chapitre yeb9a na9es.**)

> **BLOCKED (0006):** tasks 14-17 yet2ajlou, 07-13 yeb9aw [~]. Task 03 w W1-4 mahbousin: bla ay qraya mel t.me bla accord ktabi (veto juriste). Awel code ki tests Python yemchiw: docs/backlog.md B1.

## الأسابيع 5-6 · الحسابات والحدود
- [~] 14. backend-dev: login Google + email، Telegram Login، device ID. (email OTP + device kmlin 0009; Google/Telegram yestennaw clés)
- [x] 15. backend-dev: check_quota أسبوعي/شهري + burst limit في Redis (0003) + tests لكل قاعدة.
- [x] 16. frontend-dev: العداد، الحائطين، أسبوع التجربة 7 أيام، المحفوظات، أزرار WhatsApp/Telegram. (API + web kmlin 2026-12-02; Telegram button mqeddem m3a login Telegram)
- [x] 17. backend-dev: Meta Pixel + CAPI بعد consent برك. STOP قبل ما تحط Pixel ID حقيقي. (consent + flag kmlin 2026-12-02; CAPI mqeddem: STOP · Mounir: Pixel ID + token)

- [x] CHAPTER END · Accounts & limits: full council on what was built + review-loop on screens, head-manager writes docs/decisions/ if needed.

## الأسابيع 7-8 · Beta
- [x] 18. data-analyst: dashboard (بحوث بلا نتيجة، retention، top-5).
- [x] 19. devops-security: VPS deploy scripts، backups، HTTPS. STOP قبل أي شراء server/domain.
- [x] 20. review-loop على الواجهة كاملة حتى 0 Blocker / 0 Major.

- [x] CHAPTER END · Beta / Gate 2: full council on what was built + review-loop on screens, head-manager writes docs/decisions/ if needed. (Council tdar 2026-12-06: GO closed beta b chourout, NO-GO public. Natija f log.md.)

## الأسابيع 9-12 · الخلاص والإطلاق
- [x] 21. backend-dev + frontend-dev: صفحة الأسعار والخلاص (package-final §6-§9)، admin تفعيل 30/90، عداد المؤسسين.
- [~] 22. backend-dev: تنبيهات Telegram bot + مقارنة الأسعار.
- [~] 23. juriste: CGU، mentions légales، الخصوصية (drafts، [LAWYER]).
- [x] CHAPTER END · Launch / Gate 3: full council. (2026-12-07: NO-GO public, GO beta b chourout, docs/decisions/0010)
- [ ] 24. STOP: الإطلاق والإشهار يحتاجو Mounir.

## 0007 RESUME (priorite 1, avant tout le reste)
- [x] R1 flag LEGAL_GATE (off par defaut) dans api search/index.py + ingest/extract.py + tests (on/off)
- [x] R2 bugs: masking.py barcode vs tel (+5 tests), extract.py album->offre multiple, trigger retrait. pytest -x -q via .venv\Scripts\python
- [x] R3 collecte t.me/s des 5 canaux (alanika04, almgalaxy, babergros, cosmetiquee1007, titosmenages), ingest, extraction regex, index (2-4 pages l qanat, backfill 60 j mazal)
- [x] R4 lancer le stack local (Docker) et verifier: recherche par nom + par photo donne des resultats reels
- [x] R5 nettoyer package-final.md: remove '5 par jour' (-> limites hebdo 0003) et '90 jours choisis' (-> 30j 0002)
- [~] R6 reprendre les taches Engine/Web restantes dans l'ordre existant (04, 08 [x]; li bqaw yestennaw Mounir wela qrar, chouf log.md)

## 0007 GEMINI REVIEW (apres R1-R6)
- [x] G1 index.py: colonne embed_attempts smallint default 0, stop apres 3 echecs (migration + test)
- [x] G2 retention.py: purge par lots de 200 (LIMIT) hors transaction unique + Storage unifie local/R2 (R2: client mzawar bark, ma tjerrebch 3la bucket)
- [x] G3 extract.py: MAX_OUTPUT_TOKENS=2048, extract_attempts: 1 retry sur erreur 5xx/reseau avant failed
- [x] G4 answer.py: tests centime vs dinar ('120 alf'=1200 DA, '45 alf'=450 DA), min_qty_unit (backlog B6/B8)
- [x] G5 API: un seul process embedding (127.0.0.1) partage par les workers, pas 1 modele par worker. pgvector halfvec si dispo
- [x] G6 mesurer sur data/verify: % prix dans image seule, % albums multi-produits, % centimes. Ecrire docs/review/stats-verify.md (data/verify = métadonnées bark: 9yas 3la 304 post f DB)
- [x] G7 benchmark OpenCLIP vs SigLIP vs DINOv2 (quand Mounir fournit les scripts/images) - ne pas changer de modele avant resultats

## 0008 (priorite 1)
- [x] L1 docs/RUN-LOCAL.md: commandes exactes (Docker, API, web, URL) pour que Mounir teste; verifier depuis zero
- [~] C1 backfill 60 jours + collecteur periodique (boucle/service, toutes les 3 h) + retention (service khlas; backfill mazal yemchi: reseau t.me bti2)
- [x] S1 bge-m3 recherche semantique CPU: mesurer RAM/latence, garder si OK sinon phonetique+trigram (ma yedkholch: docs/review/bge-m3-ram.md)
- [x] W1 page /today + bouton bellegh (endpoint alertes)
- [x] T14-17 taches 14 a 17 de la file (Gate 1 reporte): 15 16 17 [x], 14 [~] ghir Google/Telegram login (mqeddmin, 0010)

## 0012 GEMINI
- [x] (2026-12-06: test reel 30 posts 30/30 valid) Ajouter Gemini comme fournisseur d'extraction dans llm.py: LLM_PROVIDER=gemini ou anthropic, cle GEMINI_API_KEY lue depuis .env, meme schema JSON strict, tests avec faux client, cout recalcule avec les prix officiels Gemini (a verifier sur le site), garder LLM_BUDGET_USD. Ne jamais afficher la cle dans les logs. Puis tester sur 30 posts reels de data/sample.

## 0015 REDESIGN HOME (priorite 1, Mounir l'a approuve le 2026-12-06)
Le site actuel parait template/generique. Modele approuve: docs/design/home-prototype.html (une page HTML autonome, a ouvrir dans le navigateur). Lire docs/design/REDESIGN.md d'abord.
- [x] D1 appliquer la direction visuelle du modele a TOUT le site web/ (ar/fr/en, RTL): couleurs (bleu #1B26D9, jaune #FFD84A, corail #FF5A36, ivoire #F5F2E9, encre #070B3B), polices (Lalezar titres, Readex Pro texte, DM Mono chiffres), boutons style enseigne (bord encre + ombre decalee). Plus de gris/bleu par defaut.
- [x] D2 page d'accueil: reprendre le modele: hero 3D (three.js, cartes produits en orbite autour d'une sphere fil de fer, survol + clic = panneau "لقيتو!"), bandeau defilant, demo photo (laser + resultats), couches 2.5D, graphique prix 30 jours avec curseur temps et alerte Telegram, section paiement RIP/CCP. Brancher la demo sur la VRAIE recherche de l'API quand c'est possible (sinon garder les exemples marques "exemple").
- [x] D3 three.js charge a la demande seulement sur l'accueil (import dynamique), pause hors ecran, prefers-reduced-motion respecte, fallback sans WebGL (cartes CSS), mobile fluide. Pas de regression de perf: Lighthouse mobile >= 80 sur /ar.
- [x] D4 appliquer le meme style a /today, /pricing, /account, /saved, /alerts (cartes d'offres: grande image, prix en DA bien visible, quantite minimale, bouton contacter). Garder tous les tests et la logique existants.
- [x] D5 verifier: ar/fr/en, RTL, mobile 390px et bureau, contraste lisible, npm run build propre, tests verts. Capture avant/apres dans docs/review/redesign.md. Ne rien pousser en ligne (pas de VPS).

## 0016 CORRECTIONS PAGE PRICING (priorite 1, demande par Mounir le 2026-12-06)
- [x] P1 /pricing (ar/fr/en): supprimer le doublon "pas de garantie de remboursement" (present sous "avant de payer" ET sous "avant de choisir"); fusionner les deux blocs, titres clairs et distincts
- [x] P2 incoherence: la phrase "le paiement n'est pas encore ouvert" (ar: الخلاص ما محلولش دروك) contredit les instructions BaridiMob/CCP. Le paiement manuel RIP/CCP est ouvert: retirer cette phrase partout (3 langues)
- [x] P3 refaire la mise en page de la liste en cartes dans le style du redesign (palette, polices, motion legere), mobile 390px + RTL, memes limites et regles qu'avant
- [x] P4 afficher payee et WhatsApp depuis NEXT_PUBLIC_PAYEE_NAME / WHATSAPP_NUMBER; prevoir NEXT_PUBLIC_CCP_NUMBER (et RIP) lu depuis l'env, masque proprement si vide; ne jamais coder le numero en dur
- [x] P5 build propre, tests verts, capture dans docs/review/redesign.md; rien pousser en ligne

## 0017 TRAVAIL SANS MOUNIR (priorite 1, demande le 2026-12-07; il dort, ne rien lui demander)
Regles: rien publier, aucune depense hors plafond Gemini 1 USD au total, jamais afficher de secret, une seule collecte a la fois (ne pas en lancer si une tourne).
- [x] Q1 events: POST /events renvoie 403 sur 3100 (voir log API). Trouver la cause (controle d'origine?), corriger, ajouter un test
- [x] Q2 G7 jeu de test: construire ~200 photos produit depuis les photos deja collectees en local (data/eval, hors git). Ecarter visages, pieces d'identite, numeros de telephone visibles. Verite terrain = meme produit vu dans plusieurs posts/canaux (hash perceptuel + doublons recadres). Ecrire scripts/benchmark_images.py (OpenCLIP vs SigLIP vs DINOv2, recall@1 et @5) et docs/review/g7.md. Ne PAS changer de modele. Si un modele ne se telecharge pas, benchmarker les autres et le dire
- [x] Q3 extraction Gemini sur vrais posts: echantillon de 50, plafond dur 0.8 USD (arret avant 1 USD), rapport de justesse par champ (prix, quantite, contact) dans docs/review/extraction.md. Cle absente = passer
- [x] Q4 scripts/start-local.ps1: lance docker, API 8010, web 3100 et collecteur (sans doublon), verifie les ports, n'affiche aucun secret (tjerreb w khdem 2026-12-07)
- [~] Q5 review-loop sur le design 0015+0016 (3 tours max), corriger ce qui est trouve, captures dans docs/review/redesign.md (2 tours: 0 Blocker, 2 Major yestennaw Mounir: RIP, smiya/contact)
- [x] Q6 ecrire docs/review/morning.md en darija court: ce qui est fait, ce qui reste, et la liste exacte de ce qui exige Mounir (CCP complet, test Telegram sur son telephone, decision Gate 3, lancement)
- Fin: ligne CHAPTER DONE 0017 dans le log. NE PAS toucher Gate 3 ni lancement.

## 0019 TOUT CE QUI NE DEMANDE PAS MOUNIR (priorite 1, demande le 2026-12-08; il dort, ne rien lui demander)
Regles: rien publier, aucun achat, aucune depense en plus du plafond Gemini deja fixe (1 USD au total, depenses deja faites comprises), jamais afficher de secret. Ne PAS changer de modele d'images, ne PAS toucher Gate 3 / lancement / decision 0001: pour tout choix qui revient a Mounir, ecrire un court dossier de decision (options, ta recommandation, risque) dans docs/review/decisions-pour-mounir.md et continuer.
- [ ] R1 robustesse API absente: si l'API est eteinte, le web affiche "ما قدرناش نجيبو الأسعار" sans aide. Messages clairs en ar/fr/en (service indisponible, reessaie), bouton reessayer, jamais de page vide; tests e2e
- [ ] R2 start-local.ps1: verifier qu'il redemarre ce qui est eteint, option -Build, verifier le port 3100/8010 avant de lancer, message final avec les adresses; ajouter scripts/stop-local.ps1
- [ ] R3 sauvegardes: script pg_dump quotidien local (garde 7 jours) + test de restauration sur une base temporaire
- [ ] R4 lire docs/review/extraction.md et docs/review/g7.md: ecrire dans decisions-pour-mounir.md ce que les chiffres disent et ce que tu recommandes (sans changer le modele)
- [ ] R5 qualite de recherche: jeu de 30 requetes realistes en darija/francais (brosse barbe, ecouteurs, etc.) sur les 633 produits, mesurer pertinence, lister les 10 pires cas et corriger ce qui est corrigeable sans changer de modele
- [ ] R6 activation Pro: Mounir active a la main apres paiement RIP/CCP. Faire un outil local simple (CLI ou page protegee, 127.0.0.1 seulement) pour chercher un compte par email/tel, activer Pro 30 jours, voir la date de fin, journal des activations
- [ ] R7 securite de base: relire origines, cookies, limites de debit, OTP; aucun secret dans les logs; rapport court
- [ ] R8 dossier beta pour Mounir: docs/runbooks/beta-pret.md = liste des achats avec ordre et ce qu'il faut a chaque etape (VPS 4 vCPU/8 GB, domaine, SMTP, stockage images, Gemini paye, avocat, ANPDP), sans rien acheter
- [ ] R9 relancer tous les tests (py, unit, e2e) et corriger les echecs; resultat dans le log
- [ ] R10 mettre a jour docs/review/morning.md: fait / reste / liste exacte de ce qui exige Mounir (CCP deja saisi, test Telegram sur telephone, test SMTP avec un vrai compte, decisions de decisions-pour-mounir.md)
- Fin: ligne CHAPTER DONE 0019 dans le log.

## 0020 ACCUEIL: INTERACTIVITE + FLUIDITE MOBILE (priorite 1, AVANT 0019; demande par Mounir le 2026-12-08)
Contexte: section "من تصويرة وحدة، تخرج بالعرض" (couches isometriques + 3 etapes). Mounir veut plus d'interactivite, un peu plus d'animation, et une version mobile qui ne fait JAMAIS ramer le site. Meme direction visuelle que 0015. Rien publier.
- [ ] A1 couches isometriques: rendre chaque couche (photo / texte / source) cliquable et survolable. Au clic ou au survol (au toucher sur mobile): la couche monte, les 2 autres s'effacent, la ligne correspondante 01/02/03 s'allume en meme temps, un petit exemple concret s'affiche. Inversement, toucher 01/02/03 active la couche. Petite animation d'entree au scroll (les couches se separent puis se recollent), textes sur les couches lisibles (pas trop petits ni trop inclines), RTL ok
- [ ] A2 micro-animations sobres ailleurs sur l'accueil: compteur qui monte pour les chiffres, apparition douce des blocs au scroll, bouton principal avec un retour tactile. Aucune animation qui bloque la lecture
- [ ] A3 FLUIDITE MOBILE (contrainte dure): pas de three.js ni de canvas lourd sur mobile ou appareil faible (largeur < 768, deviceMemory <= 4 ou hardwareConcurrency <= 4, ou connexion lente/saveData): a la place une image/poster statique + animations CSS (transform/opacity seulement). Tout ce qui est anime se met en pause hors ecran (IntersectionObserver) et quand l'onglet est cache. Pas de listener scroll non passif, requestAnimationFrame unique, DPR plafonne a 1.5. prefers-reduced-motion respecte
- [ ] A4 mesurer: Lighthouse mobile /ar performance >= 85, TBT < 200 ms, CLS < 0.05; test e2e en emulation mobile 390px; verifier ar/fr/en
- [ ] A5 captures avant/apres dans docs/review/redesign.md et ligne CHAPTER DONE 0020 dans le log
- Ensuite enchainer avec 0019.
