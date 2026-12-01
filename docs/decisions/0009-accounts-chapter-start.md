# 0009 · CHAPTER START "Accounts & limits" (tasks 14-17)

- Tarikh: 2026-12-01
- Li 7edrou: cto-architect, product-manager, devops-security, juriste, cfo-comptable, qa-tester, customer-voice (simulation), growth-marketer. Raïs: head-manager
- L7ala: mqarrar
- Qabel l taraju3: na3am (flags + code local, walou ma yetlanca)
- Tarikh l muraja3a: CHAPTER END (ba3d T17), wela 2026-12-15 ila mazal ma khlasch
- Y7taj muwafaqa Mounir: la bach nbdaw. Na3am l STOP li ta7t

## L qarar
Nebniw T14-17 daba, local (0007/0008). Login b email + OTP (code f terminal), Google/Telegram yeb9aw l ba3d. Serveur wa7dou yqarrar chnou yban. Free: 20/50 photo, 40/100 name (semana/chhar), 3 offres, essai 7 youm. Contact ta3 jomladji abadan ma yetsekker. Quota f Postgres, burst f Redis. Pixel mtfi. Jehd: ~6 youm (taqdir cto). Ma nzidou 7atta daf3a wela déploiement.

## P1-P7: nihai, yetnaffed f code

### P1 Auth · tbeddil
- `APP_ENV=local|production`. Ma kaynch wela valeur ghalta = production.
- OTP: 6 arqam, 10 min, 5 essais (atomique), code jdid ylghi l qdim. 3 codes/h l email, 30/h global (khtiyar tani, yetbeddel), 10/h l IP (Redis). HMAC b clé men env, bla clé = ma yebdach (ghir ki `ACCOUNTS=on`). Nafs réponse ila email kayen wela la.
- `OTP_DEV_PRINT` défaut off. Ykhdem ghir m3a `APP_ENV=local`. F production = boot yfchel.
- Session: token 256 bit, cookie HttpOnly + SameSite=Lax (+ Secure barra local), hash f Postgres, 30 youm (khtiyar tani), token jdid f kol login, logout. Check `Origin` f kol POST.
- Colonnes `terms_version`, `terms_accepted_at` (nullable, yet3ammrou ki tkoun page CGU).
- Suppression compte: sessions, OTP ta3 l email, devices, searches, saved, compteurs. `searches` aqdam men 12 chhar yetmes7ou (lignes) f service ta3 retention.
- Google + Telegram Login: **ma yetktbouch daba**, 7atta bouton ma yban. Telegram widget y7taj domaine (y2akked qbel l code).

### P2 Device · yes b chorout
- Cookie aléatoire, hash f `devices`, session marbouta b device. `devices_max`, `active_sessions_max`, `device_swaps_week` men entitlements (login jdid yfassakh session l qdima ki tfout l 7add).
- Device jdid w blayes 3amrin: swap automatique ila mazal swap f 7 youm (cookie mamsou7a marra = temchi). Tanya = refus b tarikh wach men nhar yqder. CLI reset l admin.
- Max 2 comptes l device. Essai marra wa7da l device w l email normalisé (trim, minuscules, Gmail bla `.` w `+tag`).
- Table `trial_claims` (HMAC email, device_hash, tarikh), bla user_id, bla email wadeh, tetmse7 ba3d 90 youm (khtiyar tani). Tab9a ba3d suppression compte.

### P3 Flag ACCOUNTS · tbeddil
- Défaut code = `on`. Ma kaynch wela ghalet = `on`.
- `off` ghir m3a `APP_ENV=local`, sinon boot yfchel. `off` = kima lyoum (bla login, quota, gating, burst).
- `.env` ta3 Mounir ma nmssouhch. `docs/RUN-LOCAL.md` + `.env.example` fihom: `APP_ENV=local`, `ACCOUNTS`, `OTP_DEV_PRINT=1`, clé HMAC. Mounir yekhtar `off` ila bgha yjerreb bla login.
- `on`: `/search/*` tlzem session (401 `auth_required`). Ma kach recherche bla compte. L mot wela taswira yeb9aw f navigateur ghir (mémoire) w tkammel wa7dha ba3d inscription.
- Bla compte: `/today`, `/offers/{id}`, `/images`, bellegh. B contact kamel.

### P4 Quota · yes, b tartib wadeh
1. Burst (Redis). 2. Lecture quota qbel embedding: 0 baqi = 7it. 3. Recherche + gating. 4. Ila 3and l user offre wa7da <30 youm tban: UPDATE conditionnel atomique (reset + incrément, transaction wa7da). 0 ligne = 7it, bla offres. 5. `searches`: user_id, device_id, counted.
- Ma yet7sabch: 0 offre, 9dam ghir, similaires mkhbyin ghir, erreur, upload ghalet, 429.
- Semana: a7ad 00:00 Africa/Algiers. Chhar: signup wela `starts_at` + n x 30 youm. 90 j = 3 périodes, bla rollover.
- Ki l plan l fa3al yetbeddel (activation, upgrade, expiration): compteurs ta3 semana w chhar yebdaw men 0. Renouvellement bakri: walou 7atta `starts_at`.
- Burst 0003: photo 10/min 120/h, name 30/min 300/h, IP 60/min 600/h (search, today, offers, OTP). 429, ma yet7sabch, alerte (log) ba3d 3 f 24h.
- Redis mtfi: recherche **fail-open** + log (quota Postgres yeb9a). Demande OTP **fail-closed** (503). Postgres tay7 = 503.
- IP = peer ta3 socket. `X-Forwarded-For` ta3 client ma ntiqouch fih. Local: kolchi 127.0.0.1, meqboul.

### P5 Gating · yes, serveur y9ess
- Free ba3d essai: 3 offres max, tartib pertinence w jdad qbel, machi b prix. "+N" = offres zayda li ychoufha Débutant; N=0 walou. Ktiba: "a9rab 3, machi darora arkhas".
- Taswira: tiers 2, 3, 4 ghir Pro/Business, 7atta f essai (0001 + 0003). Free/Débutant: 3adad 7a9i9i ta3 similaires, bla taswira, bla data f JSON. Recherche b smiya: ma kach gating b tier.
- Essai: `created_at` + 7 x 24h. Offres kamlin, comparaison, `/today` kamel (kima Débutant). Quota, saved, devices, alertes = Free.
- `/offers/{id}`: l offre kamla b contact l kol. `other_offers` ghir ki `comparison` (essai/payé), sinon vide + N.
- `/today`: bla compte w Free: `offset=0`, 10 produits max, 3 offres max f produit (jdad). Offset >0 = 403. Filtres wilaya/catégorie ghir `arrived_today_filters` (Pro/Business), sinon 403 (bla hadi l filtres yfoutou 7add 10).
- Next: cookie yet3adda f fetch côté serveur; réponses gated `no-store`.

### P6 UI + saved · tbeddil
- 3addad (semana, chhar, tarikh reset), toast ba3d recherche li tet7seb, 2 7yout, bandeau essai b tarikh, package-final §3-§6. Prix men `plan_prices`; 30 j mkhtar f awel khlas, 90 j f renouvellement.
- "Kmml": WhatsApp b message jahez (plan, mudda, prix), numéro men env. Fergh: bla bouton, ster "الخلاص مازال ما تحلش". Lien "kol l plans" mkhbi 7ta T21.
- Saved 10/50/500: **référence + title + post_url + tarikh**. **Bla snapshot contact, bla prix, bla taswira.** Contact w prix yetqraw live men l offre.
- Offre tmse7at (60 j wela qraya jdida): carte tban "ma bqatch", title + lien post. Qraya jdida: ta3awed tetrbat b post ila kayen offre wa7da.
- Qanat tna77at/retrait: saved ta3ha yetmes7ou. Downgrade: saved yeb9aw, ghir ziyada tetblokka.
- CLI `grant` (source='grant') bach nejjerbou plans.

### P7 Pixel · tbeddil: daba ghir consent + flag
- Bla `META_PIXEL_ID`: walou, 7atta bannière. B ID: bannière, ma yet7ammel script qbel accord. "Refuser" nafs 7ajm "Accepter", retrait momkin, choix + version + tarikh.
- Events: PageView, Search (bla klimat), CompleteRegistration (ba3d OTP s7i7), Contact (click jomladji, bla numéro/URL), InitiateCheckout (kmml, DZD). `autoConfig` w advanced matching mtfiyin. Klimat l recherche ma yekhrjouch, 7atta f URL.
- CAPI (serveur yverifi consent, `event_id` dedup, token f serveur ghir): ba3d Pixel ID.

## Tertib ta3 l khdma
1. T14a: flags + migration + OTP + sessions + Origin + logout + suppression + ecrans login.
2. T14b: devices, swap, trial_claims, CLI reset/grant.
3. T15a: plan fa3al (essai/abonnement) + gating P5.
4. T15b: quota atomique + burst Redis (librairie `redis`).
5. T16: UI + saved.
6. T17: consent + flag.
7. CHAPTER END: council kamel + review-loop 3la les ecrans.

## Tests obligatoires (pytest b groupes, REQUIRE_DB=1)
- Auth: OTP expiré/mos3amel/ghalet merfoud; 50 vérifications ghalta f nafs l we9t: ghir 5 yetqeyymou; 3/h; Origin ghalet; logout; boot yfchel (`off` wela `OTP_DEV_PRINT` f production); suppression = 0 ligne b user_id/email.
- Device: Free device tani (swap, mba3d refus); compte 3 f device merfoud; essai tani merfoud, 7atta ba3d suppression.
- **Concurrence: baqi 1, 20 talab f nafs l we9t: wa7da bark tet7seb w twarri offres** (+ awel ligne ta3 compteur).
- Quota: 20/21, 50/51, 40/41, 100/101, w 7doud kol plan; sebt 23:59 / a7ad 00:00 Alger; j30/j60/j90; ghyab 65 j; activation; cas "ma yet7sabch".
- Burst: 11/min, 121/h, name 31 w 301, IP 61 w 601; 429 bla comptage; alerte; Redis mtfi; XFF mzawar.
- Gating: JSON Free <=3, bla similaires; contact 100% f kol plan w endpoint (0001); essai j7 ±1 s; `/offers/{id}`, offset, limit, filtres.
- Saved: 11 merfoud f Free; offre mamsou7a; retrait = 0 ligne; downgrade.
- Pixel: bla ID wela bla accord = 0 requête l Meta; b accord (ID mzawar, réseau intercepté): bla klimat, email, numéro.

## STOP li lazem Mounir (ma ywa9fouch T14-17)
- SMTP wela Google client ID: qbel ay user ghirou (Beta/Gate 2). Ay service b flous: muwafaqa qbel.
- Bot Telegram token + domaine: qbel Telegram Login.
- Meta Pixel ID + token CAPI: STOP qbel ay ID 7a9i9i.
- Numéro WhatsApp Business f env: bla bih ma kach bouton "kmml".
- Autopilot ya7bes ghir: bug s3ib, 2 echecs mtabqin (0008), disque ta7t 1 GB.

## Yet2ajjel, w 3lach
| Chnou | 3lach |
|---|---|
| Google/Telegram Login | bla clés w domaine ma yetjerrbouch b se7 (cto, PM) |
| Envoi email 7a9i9i | SMTP mazal, prix mazal ma t3rfch |
| CAPI | bla Pixel ID ma fih 7atta fayda (cto, PM) |
| Recherche bla compte | quota jdid + farming, 0 mesure |
| Limiter mémoire ki Redis mtfi; IP 7a9i9iya b proxy mawthouq | local ghir; **obligatoire qbel public** |
| Alertes, historique prix, CSV, Business seats, feed "daily", onboarding "wach tbi3", page prix (T21), khlas + khana ta3 muwafaqa | barra T14-17 |

## L aswat
| 3odw | Sout | Sebba f ster |
|---|---|---|
| cto-architect | b chorout | quota atomique, gating f serveur |
| product-manager | b chorout | P3, P5, login 7a9i9i qbel beta |
| devops-security | b chorout | OTP brute force |
| juriste | b chorout | suppression, bla snapshot contact, consent |
| cfo-comptable | b chorout | farming + limites OTP |
| qa-tester | b chorout | tests kamel khodr |
| customer-voice (simulation) | b chorout | P2, P3, P6 |
| growth-marketer | b chorout | P3, P5, P7 |

Ma kach veto.

## 3lach had l qarar
1. `/offers/{id}` w `/today?offset` yfoutou 7doud Free (cto): gating f serveur, machi f front.
2. Quota f Postgres + test concurrence (cto, qa, cfo). Incrément ba3d recherche: erreur wela crash ma yet7esbouch, bla refund.
3. Offres tetmse7 b 60 j w b retrait (juriste, devops): contact mkhzen f saved yweli qdim wela mna77i.
4. Bla clés, OTP f terminal = 0 DA (cfo) w yetjerreb lyoum; l baqi ma yetjerrebch (cto, PM).
5. Essai = Débutant (0003), similaires = Pro/Business (0001): ma nbeddlou 7atta qarar qdim (PM, growth).

## Li ma ttafqouch, w 3lach tjawzna rayhom
- PM (défaut `off`): rfedna. Nsyan ta3 variable lazem yseker, machi y7ell (devops). Mounir 3andou `off` b ster.
- customer-voice (2 recherches bla compte; Yacine w Samia ma ybghouch compte qbel): rfedna daba. Machi kol personas rafdin; `/today` + contact maftou7in w recherche tkammel wa7dha. Taman: friction mazal ma mqissach.
- customer-voice, cfo, growth (snapshot contact): qbelna title + lien bark. Taman: ba3d 60 j l user yrou7 l post bach yel9a numéro.
- customer-voice (device ma yetblokach): qbelna nos. Swap wa7ed automatique, tani merfoud (0001).
- devops (réservation qbel recherche + refund): rfedna, UPDATE ba3d recherche y3ti nafs l 7add. Taman: talabat parallèles y7sbou compute zayed, burst y7ddou. Limiter mémoire: mqeddem.
- juriste (fail-closed OTP) vs devops (OTP bla Redis): vérification w limites email f Postgres, demande tseker ila Redis mtfi.
- cfo/qa (suppression + inscription): essai ma yet3awedch (`trial_claims`), bssa7 quota Free yetsfar. Meqboul local (~50 recherches taswira x 0.05 DA = 2.5 DA, taqdir cfo). `trial_claims` y2akkedha juriste qbel public.

## Makhater w kifach nraqbouhom
| Khatar | Mou2echir | 3ataba li t3awed t7ell l qarar |
|---|---|---|
| Seuils ma t9assouch (0/200): Free/Débutant ma ychouf walou f taswira (PM) | % recherches taswira b similaires mkhbyin ghir | >50% 3la 50 recherche (khtiyar tani) → P5 |
| Bypass ta3 7doud | offres fouq l 7add, comparaison l Free | 7ala wa7da = blocker |
| Scraping b `/offers/{id}` wa7da wa7da | burst IP | qbel public, ba3d proxy mawthouq |
| Device yblokki user 7a9i9i | refus swap | refus wa7ed f test 7a9i9i → P2 |
| Compte qbel recherche yherreb (growth, hypothèse) | inscriptions li ma kemlouch f beta | >50% (khtiyar tani) → P3 |
| Farming | comptes l device / bla cookie | >2 → vérification aqwa |
| Fail-open | log Redis | qbel public n3awdou P4 |

## Maham
- [ ] backend-dev: T14a, T14b, T15a, T15b, T17.
- [ ] frontend-dev: ecrans login, T16, bannière consent.
- [ ] qa-tester: lista tests fouq, b groupes.
- [ ] devops-security: review OTP/sessions/Origin f CHAPTER END; proxy IP qbel public.
- [ ] juriste: `trial_claims` + texte consent qbel public.
- [ ] product-manager + customer-voice: 5 vendeurs 7a9i9iyin qbel beta (P3, P2).
- [ ] Mounir: ssotor ta3 `.env` (RUN-LOCAL); clés ki ybghi.

## Masader
- docs/councils/2026-12-01-accounts-chapter-start/ (00-08)
- 0001, 0003, 0007, 0008 · migrations 0003/0004 · docs/review/package-final.md §3-§7
