# 06 · devops-security

**Ra2y:** NO-GO public. GO beta mghlouqa.

**3lach:** infra ghir fichiers, ma tjerrbetch 3la server. Prod bla envoi email: OTP yrje3 503, 7ta wa7ed ma ytsejel.

**Makhater:** restore ma tjerrebch; compose m7seb 3la 16 GB; docs/runbooks/ ma kaynch; bot detection ma kaynch.

**Wach n7taj (Claude):** envoi OTP SMTP, tuning 8 GB, runbooks, load test 50.

**Checklist Mounir:**
1. VPS Ubuntu 24.04 (4 vCPU/8 GB) + domaine, DNS A -> IP.
2. 7sab SMTP, bucket R2/B2, Gemini billing.
3. 2FA: hebergeur, registrar, bucket.
4. `age-keygen` f PC, private key f 2 blayes.
5. `HARDENING.md`.
6. Clone, `/etc/lguitou/env.prod` (DOMAIN, passwords, `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, budget, backup, Telegram alerts), CLIP weights.
7. `deploy.sh`, timers, `restore.sh --test`, test alerte.

**Vote:** GO beta (ghir ba3d OTP + restore OK).
