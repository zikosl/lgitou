# VPS hardening checklist (do before the first deploy)

Tick each line on the server. Commands are for Ubuntu 24.04 / Debian 12.

## 1. Users and SSH
- [ ] Create a non-root sudo user: `adduser deploy && usermod -aG sudo,docker deploy`.
- [ ] Copy your public key to `~deploy/.ssh/authorized_keys` and test a second login BEFORE the next step.
- [ ] `/etc/ssh/sshd_config.d/99-lguitou.conf`:
  ```
  PermitRootLogin no
  PasswordAuthentication no
  KbdInteractiveAuthentication no
  PubkeyAuthentication yes
  MaxAuthTries 3
  LoginGraceTime 20
  AllowUsers deploy
  ```
  then `sshd -t && systemctl reload ssh`. Keep the first session open until the second login works.
- [ ] Hosting panel: enable provider snapshots and the console (recovery if SSH breaks).

## 1b. Second factor for the admin (SSH is the only admin door: there is no admin page)
- [ ] `apt install libpam-google-authenticator`, then as `deploy`: `google-authenticator -t -d -f -r 3 -R 30 -w 3`. Keep the emergency codes OFF the server.
- [ ] `/etc/pam.d/sshd`: comment out `@include common-auth`, add `auth required pam_google_authenticator.so`.
- [ ] In `99-lguitou.conf`: `KbdInteractiveAuthentication yes` and `AuthenticationMethods publickey,keyboard-interactive` (password logins stay off).
- [ ] `sshd -t && systemctl reload ssh`. Keep the first session open; a second login must ask for key AND code.
- [ ] Turn on 2FA at the hosting provider, the domain registrar and the backup storage: each of them can take the server.
- [ ] Scheduled deploys or timers never log in over SSH with this user without the code: they run on the server.

## 2. Firewall (ufw)
```sh
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp      # or your custom SSH port
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 443/udp     # HTTP/3
ufw enable
```
Docker writes its own iptables rules and ignores ufw for published ports. That is why the
prod compose file publishes ONLY Caddy (80/443) and nothing for Postgres or Redis.
Check from OUTSIDE the server after every deploy: `nmap -Pn -p 5432,6379,3000,8000 <ip>` must show all closed or filtered.

## 3. fail2ban
```sh
apt install fail2ban
```
`/etc/fail2ban/jail.d/lguitou.local`:
```
[sshd]
enabled = true
maxretry = 4
findtime = 10m
bantime = 1h
bantime.increment = true
```
`systemctl enable --now fail2ban`, then `fail2ban-client status sshd`.

## 4. Updates
- [ ] `apt install unattended-upgrades` and enable security updates.
- [ ] Reboot window noted (after a backup, never during a deploy).
- [ ] Docker images are pinned by tag in compose. Update them on purpose, one at a time, after a backup.

## 5. Services
- [ ] Postgres: no `ports:` in `docker-compose.prod.yml`. Admin access: `docker compose ... exec postgres psql`.
- [ ] Redis: password set (`REDIS_PASSWORD`), no published port, `noeviction`.
- [ ] `/etc/lguitou/env.prod`: `chown root:root`, `chmod 600`, directory `chmod 700`. Outside git.
- [ ] Backup key: age private key stored OFF the server (password manager + offline copy). The server holds only the public key.
- [ ] Telegram session files (`*.session`) are not on this VPS unless the ingestion needs them; if so `chmod 600` and in the backup scope decision.
- [ ] Time sync on: `timedatectl` shows `System clock synchronized: yes` (OTP and quota resets depend on it).

## 6. Rate limits (reminder, enforced in the app, tests exist)
- Weekly and monthly quotas in Postgres, burst limit in Redis (decision 0003 and 0009). Redis down = burst fails open and alerts; quota still holds in Postgres.
- Caddy caps request bodies at 12 MB. Per-IP limits at the proxy need the `caddy-ratelimit` plugin (custom build): not enabled, add only if the burst limiter is not enough.
- Real client IP: Caddy sets `X-Forwarded-For`, uvicorn runs with `--proxy-headers` and trusts it because the API port is not published. If the API is ever published, set `--forwarded-allow-ips` to the Caddy address only.
- Database: the API and the collector use `lguitou_api` and `lguitou_worker` (no DDL; plans, prices, subscriptions and burst limits are read-only). Only the `admin` tool container holds the owner password.
- Bot detection on search and contact reveal: tracked separately.

## 7. After setup
- [ ] `ssh -o PreferredAuthentications=password deploy@ip` is refused.
- [ ] `ufw status verbose` matches section 2.
- [ ] SSL Labs / `curl -I https://DOMAIN` shows HSTS and the other headers.
- [ ] A backup restored with `restore.sh --test` (README step 9).
