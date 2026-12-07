# VPS beta · li lazem b tartib (0010, chapitre A)

Ma tjerrebch 3la server: awel marra qra kol khtwa qbel ma dirha. Details: `infra/deploy/README.md`, `HARDENING.md`.

## Mounir (flous w 7sabat)
1. VPS Ubuntu 24.04, 4 vCPU / 8 GB + domaine. DNS A -> IP.
2. 7sab SMTP (host, port 587, from, user, password), bucket R2/B2, billing Gemini.
3. 2FA 3la hebergeur, registrar, bucket.
4. `age-keygen` f PC ta3ek, private key f 2 blayes (ma tetla3ch l server).

## Server
5. `HARDENING.md` kamel.
6. Clone, `/etc/lguitou/env.prod` men `infra/deploy/.env.prod.example` (DOMAIN, passwords, AUTH_HMAC_KEY, SMTP_*, GEMINI_API_KEY, budget, backup, alertes), poids CLIP.
7. `deploy.sh`, timers (`systemd/lguitou-timers.md`).

## Qbel awel testeur
8. Ab3at code l email ta3ek mel site. Ila 503 `email_unavailable`: chouf SMTP_* w log ta3 api (`OTP mail failed: <type>`).
9. `restore.sh --test` mel PC ta3ek. Kteb natija f `docs/runbooks/backup-restore-log.md`.
10. Test alerte (waqqef redis 6 min).
11. Load test ~50 users 3la `/search`, ns9 RAM w DA/search. > 0.05 DA = council.
12. Avocat, privacy/CGU m9boulin, ANPDP. Mba3d testeurs.

## Ila fsed chi 7aja
- Rollback: `deploy.sh --rollback`.
- Base: `restore.sh --live <fichier> <key>` (yms7 l base l7aliya, yseqsik qbel).
