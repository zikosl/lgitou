# 0010 · Gate 3: NO-GO public, GO beta mseker b chourout

- Date: 2026-12-07 · Hadrou: cto, cfo, juriste, product-manager, customer-voice (simulation), devops-security
- Status: mqtara7 (lancement, flous w filings 3and Mounir) · Reversible: ih · Review: 2027-01-04, wela qbel ila chourout beta kmlou

## Qrar
**NO-GO public. Ma kayen la lancement la paiement daba.** GO l beta mseker ~50 testeurs m3rofin, majjaniya, ghir ki chourout A ykmlou. Lyoum: Gate 1 = 0/200, chourout Gate 2 = 0 tdaret, ma kayen la VPS la domaine. Gate 3 (20 abonnés payants) ma yebdach qbel chourout B. Ma tlanca w ma tchra walou.

## Votes (GO public 0/6)
| 3odw | Vote | Sabab |
|---|---|---|
| cto-architect | GO beta | VPS, restore, load test, Gate 1 mazal |
| cfo-comptable | GO beta | cout/search ma t9assch; ma nqdrouch nencaissiw nqi |
| juriste | GO beta (bla khlas) | NIF, ANPDP, avis avocat mazal |
| product-manager | GO beta | retention w tsawer s7i7a ma t9assouch |
| devops-security | GO beta | ghir ba3d OTP + restore OK |
| customer-voice | GO beta (advisory) | tswira s7i7a ma tjerrbetch, thiqa f paiement WhatsApp |

## Vetoes (kamel mtab9in)
- **juriste:** lancement public w ay paiement, 7ta: avocat, auto-entrepreneur + NIF, ANPDP, accord qanawat wela source mosarra7a, CGU/privacy/mentions m3ammrin, CSV/historique mabniyin wela mna7yin. INAPI machi chart.
- **cto-architect:** GO public, 7ta VPS/deploy + restore test + load test/cout/search + Gate 1 OK.
- **cfo-comptable:** public payant qbel cout/search. Ma kayen la veto 3la pricing.

## 3lach
1. Qualité ma t9assatch 3la s7i7: G7 (CLIP R@1 0.88) synthétique, machi Gate 1 (cto, product-manager).
2. Infra ghir fichiers, restore ma tjerrebch, prod kanet bla envoi email (devops).
3. 0007 w 0008 kanou l usage perso/test. Testeurs w clients machi had l cas (juriste).
4. Marge ~98% (estimation) ma tkfich bla cout/search mqass (cfo).
5. Trade-off: nt2akhrou 3la revenu w 3la hnaya.me, bach ma nbi3ouch haja ma tjerrbetch.

## Li ma ttafqouch
- ANPDP qbel testeurs: juriste tlebha, Gate 2 ma kanetch fiha. **Zdnaha:** risque données kayen 7ta f beta.
- product-manager 7at 200 tsawer qbel beta. **Ma khdinahach:** beta hiya li tjib tsawer (cto). Gate 1 yb9a chart qbel public.
- CSV/historique: bni wela n7i. **Mqtara7: n7iwhom mel offre**, ma nebniwhomch daba. Tbdil 3la 0001, lazem OK Mounir.

## Chourout b tartib
### A. Qbel beta
| # | Mounir | Code (Claude) |
|---|---|---|
| 1 | Cash disponible: charges fixes 3 chhor <= cash; OK VPS 4 vCPU/8 GB, domaine, Gemini paid | SMTP sender (env): **en cours had session, ma tjerrebch b 7sab s7i7** |
| 2 | 7sab SMTP, bucket R2/B2, billing Gemini, 2FA, `age-keygen` (key f 2 blayes) | tuning 8 GB, runbooks |
| 3 | HARDENING.md, DNS, env.prod, deploy.sh, timers, test alerte | test OTP b SMTP s7i7, `restore.sh --test`, load test ~50, cout/search |
| 4 | Avocat, privacy/CGU m9boulin, ANPDP, mba3d testeurs | privacy/CGU m7dtin b rad l'avocat |

### B. Qbel public w awel paiement
| # | Mounir | Code (Claude) |
|---|---|---|
| 5 | Jib 200 tsawer s7i7a (mel beta); 5 vendeurs yjerrbou | Gate 1: top-5 >= 70% |
| 6 | Beta: >= 30% yrj3ou 3 jours/semaine | mesure retention w cout/search |
| 7 | Auto-entrepreneur + NIF (ANAE), accord qanawat, mentions | n7i CSV/historique (ba3d OK) |
| 8 | RIP/CCP b yeddou; activation < 48 h | journal paiements (date, plan, montant, methode, ref) |
| 9 | Qrar lancement (task 24) | review-loop 0 Blocker / 0 Major (2 Major kanou: RIP, footer) |

## Makhater w mora9aba
| Khatar | Metric | 3tba li t3awed t7el l qrar |
|---|---|---|
| Cout | DA/search | > 0.05 DA |
| 8 GB ma tkfich (architecture: 16 GB) | load test ~50 | fchel: cfo yqarrar budget |
| Perte données | restore test | fchel: ma kayen la testeurs |
| Telegram / données (kayen 7ta f beta) | blocage, ban, chkaya | 1 cas: nwaqfou collecte, council |
| Bots (detection ma kaynch) | trafic anormal | 1 incident |
| Qualité | Gate 1 top-5 | < 70% |

## Sources
- docs/councils/2026-12-07-launch-gate3/
