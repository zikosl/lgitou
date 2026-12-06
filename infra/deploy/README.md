# Production deploy: one VPS

Files only. Nothing here buys, connects or deploys anything by itself.
Stack: Caddy (HTTPS automatic) -> Next.js web -> FastAPI api, plus worker (collector), Postgres + pgvector, Redis.
`APP_ENV=prod`, `ACCOUNTS=on`, `OTP_DEV_PRINT=0` are forced in the compose file.

| File | Role |
|---|---|
| `docker-compose.prod.yml` | the stack, only Caddy publishes ports |
| `Dockerfile.app`, `Dockerfile.web` | images (CPU torch, no CUDA) |
| `Caddyfile` | TLS, security headers, body limit |
| `.env.prod.example` | variables, no secrets |
| `deploy.sh` | backup check, pull, build, migrate, up, healthcheck, rollback |
| `backup.sh`, `restore.sh` | nightly encrypted dump, restore and restore test |
| `healthcheck.sh` | probe and Telegram/webhook alerts |
| `systemd/lguitou-timers.md` | timers, cron, monthly restore test |
| `HARDENING.md` | ssh, ufw, fail2ban checklist |

## Steps (after Mounir buys the VPS and the domain)

Sizing in docs/architecture.md: 8 vCPU / 16 GB. Postgres tuning in the compose file assumes 16 GB.

1. DNS: `A` record `DOMAIN -> VPS IPv4` (and `AAAA` if IPv6). Wait until `dig +short DOMAIN` answers. Caddy needs ports 80 and 443 reachable to get the certificate.
2. First login, then follow `HARDENING.md` sections 1 to 4 (user, ssh, ufw, fail2ban, updates).
3. Install: `apt install docker.io docker-compose-v2 git age rclone curl` (or Docker's official repo).
4. Clone: `sudo mkdir -p /srv/lguitou && sudo chown deploy /srv/lguitou && git clone <repo-url> /srv/lguitou/repo`.
5. Env file:
   ```sh
   sudo install -d -m 700 /etc/lguitou
   sudo install -m 600 /srv/lguitou/repo/infra/deploy/.env.prod.example /etc/lguitou/env.prod
   sudo nano /etc/lguitou/env.prod     # fill DOMAIN, ACME_EMAIL, passwords, AUTH_HMAC_KEY, ...
   ```
   Generate secrets with `openssl rand -hex 24` (AUTH_HMAC_KEY: `-hex 32`). Letters and digits only.
6. Backup key, on your own machine (never on the server): `age-keygen -o lguitou-age.key`. Put the `age1...` public key in `BACKUP_AGE_RECIPIENT`. Store the private key in two places off the server.
   Off-server target: `rclone config` (any bucket you own, e.g. Backblaze B2 or R2), then set `BACKUP_RCLONE_REMOTE`.
7. Photo model weights (only if photo search is on): copy the weights file to `CLIP_WEIGHTS_DIR`, set `CLIP_WEIGHTS_FILE` and `CLIP_WEIGHTS_SHA256`.
8. First backup (empty database is fine): `ENV_FILE=/etc/lguitou/env.prod infra/deploy/backup.sh` needs the stack up, so start data services first:
   ```sh
   export ENV_FILE=/etc/lguitou/env.prod
   docker compose -f infra/deploy/docker-compose.prod.yml --env-file $ENV_FILE up -d --wait postgres redis
   ```
   Then run `deploy.sh` (it takes a same-day backup itself if none exists).
9. Deploy: `ENV_FILE=/etc/lguitou/env.prod infra/deploy/deploy.sh`. First run builds the images (torch download, 10 to 20 minutes, needs 4+ GB free RAM).
10. Timers: `systemd/lguitou-timers.md` (backup 03:30, healthcheck every 5 min).
11. Restore test from your machine: `restore.sh --test FILE KEY` (see the timers file). Do it once BEFORE launch, then monthly.
12. Telegram alerts: create a bot with BotFather, send it a message, read the chat id from `https://api.telegram.org/bot<TOKEN>/getUpdates`, fill `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. Test: stop `redis` for 6 minutes, expect an alert, start it again.
13. From outside: `nmap -Pn -p 5432,6379,8000,3000 <ip>` all closed, `curl -I https://DOMAIN` shows HSTS.

## Everyday

- Deploy: `ssh deploy@vps 'ENV_FILE=/etc/lguitou/env.prod /srv/lguitou/repo/infra/deploy/deploy.sh'`
- Roll back: same with `--rollback`. Images of the previous deploy are kept. Migrations are forward-only: a rollback that needs an older schema means restoring a backup (runbook).
- Logs: `docker compose -f infra/deploy/docker-compose.prod.yml --env-file /etc/lguitou/env.prod logs -f --tail=100 api`
- Support commands (quote, activate, add-seat) and reports run with the owner role: `docker compose ... run --rm admin python -m lguitou_api.accounts.admin --help`
- Arrival alerts, once `ALERTS_BOT_TOKEN` and `TELEGRAM_BOT_USERNAME` are filled: `docker compose ... --profile bot up -d bot`

## Known gaps (tracked, not solved here)

- Embed server (`EMBED_URL`) listens on 127.0.0.1 inside its container only, so it is not wired: each process loads the model itself. With 16 GB this is acceptable for api + worker (the worker frees memory between steps). Wire it later if RAM is tight.
- Not tested on a real server. The compose file is validated with `docker compose config` only; images were not built on the dev PC (RAM). First real build happens on the VPS.
- Telethon sessions and the Telegram ingestion mode are outside this stack (the collector reads public pages).
- Database roles: the API and the collector log in with least-privilege roles (`lguitou_api.db.roles`, tested). Admin 2FA is a second factor on SSH, the only admin door (HARDENING.md section 1b), not yet tried on a server. Bot detection: separate task.
- Cost: report the VPS, domain and backup storage bill monthly to cfo-comptable.
