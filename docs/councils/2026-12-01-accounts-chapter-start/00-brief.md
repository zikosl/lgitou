# Brief · CHAPTER START "Accounts & limits" (tasks 14-17) · 2026-12-01

## Waqe3 (nafs l faits l kol, ma tbeddlouhomch)
- Mounir: usage perso/test, ghir f PC ta3o (127.0.0.1). 0007: ma kach blocage juridique. 0008: Gate 1 meqeddem, 14-17 m7elloulin. Pas de clé API: STOP ghir bug s3ib, clé indispensable, 2 echecs.
- Kayen: collecteur kol 3h, recherche smiya + taswira, `/today`, zr bellegh. Bla compte, bla quota. API: FastAPI + psycopg, web: Next.js.
- Schema deja kayen (migrations 0003, 0004): users(email, google_sub, telegram_user_id), devices(device_hash), searches(user_id, counted), plans, plan_entitlements, subscriptions, usage_counters(week_start dimanche, period_start 30 j), burst_limits (compte: photo 10/min 120/h, name 30/min 300/h; IP 60/min 600/h).
- Redis kayen f docker; librairie python `redis` mazal ma tinstallach. PC: 7.4 GB RAM (~1.5 fra4a), disque ~2.5 GB.
- Ma 3andnach: Google client ID, Telegram bot token, SMTP, Meta Pixel ID/token. Mounir wa7dou ydir had les comptes.
- 0001 + 0003: contact ta3 jomladji abadan ma yetsekker. Free 20/50 photo, 40/100 name (sem/mois), 3 offres f kol recherche, 7 youm essai kamel (kima Débutant), saved 10, `/today` awel 10. Recherche bla offre wela ghir 9dam: ma tet7sabch.
- 0003: burst 429, ma yet7sabch, alerte admin ba3d 3 f 24h.
- UI: docs/review/package-final.md §3-§6 (inscription 3 turuq, 3addad, 2 7yout, essai). Page prix = task 21 (mazal).

## Propositions (7ott yes/no/tbeddil l kol wa7da)
- P1 Auth: sessions b cookie opaque (HttpOnly, SameSite=Lax), hash f Postgres. Email + code OTP daba: bla SMTP, l code yetkteb ghir f terminal ta3 API (mode dev, ghir local). Google w Telegram Login: code + vérification mktoubin w mjerrbin b clés mzawra, mtfiyin 7ta Mounir y3ti les clés (STOP).
- P2 Device ID: cookie aleatoire, hash f `devices`, devices_max men plan, swap 1/semaine.
- P3 Bla compte: flag `ACCOUNTS=on|off`. on (défaut): recherche tlzem compte (Free), `/today` bla compte = awel 10. off: kima lyoum (Mounir yjerreb bla login).
- P4 Quota: check + incrément atomique f Postgres (usage_counters), l compteur yzid ghir ki ykoun offre jdida (<30 j). Zouj talabat f nafs l we9t ma yfoutouch l 7add. Burst f Redis; ila Redis mtfi: recherche tkhdem w log (fail-open) wela 503 (fail-closed)?
- P5 Free: 3 offres ghir (a9rab, jdad qbel, machi b prix), "+N" 7a9i9i; photo: similaires mkhbyin 3la Free/Débutant men ba3d l essai. Serveur y9ess, machi l front.
- P6 T16: 3addad, 2 7yout, bandeau essai, saved offers (10/50/500, snapshot titre+contact wela référence tmout m3a 60 j?). Bouton "kmml" f l7it: WhatsApp (numéro ghir men env, ila ferghin ma yban walou).
- P7 T17: Pixel + CAPI mtfiyin bla `META_PIXEL_ID`. Consent bannière qbel ay script; bla consent walou yetba3at. CAPI: PageView, Search (bla kalimat), CompleteRegistration, WhatsApp click. STOP qbel Pixel ID 7a9i9i.

## Rapport (max 150 kelma, Darija latine)
Raayek 3la P1-P7 (yes/no/tbeddil b ster) · akbar khatar · 7aja wa7da lazem test · sout: mwafe9 / mwafe9 b chorout / veto.
