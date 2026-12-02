# Timers and cron (copy to the VPS)

Repository path on the VPS: `/srv/lguitou/repo`. Env file: `/etc/lguitou/env.prod`.

## systemd (recommended)

`/etc/systemd/system/lguitou-backup.service`

```ini
[Unit]
Description=Lguitou encrypted database backup
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
Environment=ENV_FILE=/etc/lguitou/env.prod
ExecStart=/srv/lguitou/repo/infra/deploy/backup.sh
OnFailure=lguitou-alert@%n.service
```

`/etc/systemd/system/lguitou-backup.timer`

```ini
[Unit]
Description=Nightly Lguitou backup

[Timer]
# 03:30 server time, outside the evening peak.
OnCalendar=*-*-* 03:30:00
RandomizedDelaySec=300
Persistent=true

[Install]
WantedBy=timers.target
```

`/etc/systemd/system/lguitou-health.service`

```ini
[Unit]
Description=Lguitou healthcheck and alerts
After=docker.service

[Service]
Type=oneshot
Environment=ENV_FILE=/etc/lguitou/env.prod
ExecStart=/srv/lguitou/repo/infra/deploy/healthcheck.sh
```

`/etc/systemd/system/lguitou-health.timer`

```ini
[Unit]
Description=Lguitou healthcheck every 5 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
```

`/etc/systemd/system/lguitou-alert@.service` (a failed backup also reaches Telegram)

```ini
[Unit]
Description=Alert for failed unit %i

[Service]
Type=oneshot
EnvironmentFile=/etc/lguitou/env.prod
ExecStart=/bin/sh -c 'curl -fsS --max-time 10 -o /dev/null "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/sendMessage" --data-urlencode "chat_id=$TELEGRAM_CHAT_ID" --data-urlencode "text=Lguitou: unit %i failed on $(hostname)"'
```

Enable:

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now lguitou-backup.timer lguitou-health.timer
systemctl list-timers 'lguitou-*'
```

## cron alternative (root crontab)

```cron
30 3 * * *  ENV_FILE=/etc/lguitou/env.prod /srv/lguitou/repo/infra/deploy/backup.sh >> /var/log/lguitou-backup.log 2>&1
*/5 * * * * ENV_FILE=/etc/lguitou/env.prod /srv/lguitou/repo/infra/deploy/healthcheck.sh >> /var/log/lguitou-health.log 2>&1
```

## Monthly restore test (on the owner's machine, not on the server)

The age private key never lives on the server, so the test runs where the key is.
First Sunday of the month, 10 minutes:

```sh
rclone copy b2:lguitou-backups ./restore-check --include 'lguitou-*.dump.age*' --max-age 2d
./restore.sh --test ./restore-check/lguitou-YYYYMMDD-HHMMSS.dump.age ~/keys/lguitou-age.key
```

Success = last line `restore-test: OK`. Write the date and result in `docs/runbooks/backup-restore-log.md`
(one line per month). A backup never restored is not a backup.
