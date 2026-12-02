#!/usr/bin/env bash
# Monitoring probe. Run every 5 minutes by lguitou-health.timer (or cron).
# Prints one line per problem and exits 1 when something is wrong, 0 when all is fine.
# Alerts (only when something is wrong, repeated at most once per hour per identical message):
#   TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID  -> owner's Telegram
#   ALERT_WEBHOOK_URL                      -> POST {"text": "..."}
# Checks: site over HTTPS, container health, Redis, disk, ingestion lag, queue depth,
#         model spending today, photo vectors computed today (cto condition, Gate 2).
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-/etc/lguitou/env.prod}"
STATE_DIR="${STATE_DIR:-/var/lib/lguitou}"
[ -r "$ENV_FILE" ] || { echo "healthcheck: cannot read $ENV_FILE" >&2; exit 1; }
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
export ENV_FILE
compose() { docker compose -f "$HERE/docker-compose.prod.yml" --env-file "$ENV_FILE" "$@"; }
psql_q() {
  compose exec -T postgres psql -U "${POSTGRES_USER:-lguitou}" -d "${POSTGRES_DB:-lguitou}" -Atc "$1" 2>/dev/null
}

problems=()
add() { problems+=("$1"); }

# 1. Public site, through Caddy and TLS (also catches an expired certificate).
if ! curl -fsS --max-time 10 "https://${DOMAIN}/api/health" 2>/dev/null | grep -q '"ok"'; then
  add "SITE DOWN: https://${DOMAIN}/api/health does not answer ok"
fi

# 2. Every container running; healthchecks green.
for svc in caddy web api worker postgres redis; do
  cid="$(compose ps -q "$svc" 2>/dev/null)"
  if [ -z "$cid" ]; then add "CONTAINER MISSING: $svc"; continue; fi
  state="$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$cid" 2>/dev/null)"
  case "$state" in
    "running healthy"|"running ") ;;
    *) add "CONTAINER $svc: $state" ;;
  esac
done

# 3. Redis (quotas and burst limit depend on it).
if ! compose exec -T redis redis-cli ping 2>/dev/null | grep -q PONG; then
  add "REDIS DOWN: no PONG"
else
  mem="$(compose exec -T redis redis-cli info memory 2>/dev/null | tr -d '\r' | awk -F: '/^used_memory:/{u=$2} /^maxmemory:/{m=$2} END{if(m>0) printf "%d", u*100/m}')"
  [ -n "$mem" ] && [ "$mem" -ge 80 ] && add "REDIS MEMORY ${mem}% of maxmemory (noeviction: writes fail at 100%)"
fi

# 4. Disk: free percent on / and on the Docker data directory.
min_free="${DISK_MIN_FREE_PERCENT:-20}"
for path in / "$(docker info -f '{{.DockerRootDir}}' 2>/dev/null || echo /var/lib/docker)" "${BACKUP_DIR:-/var/backups/lguitou}"; do
  [ -d "$path" ] || continue
  used="$(df -P "$path" | awk 'NR==2{gsub("%","",$5); print $5}')"
  free=$((100 - used))
  [ "$free" -lt "$min_free" ] && add "DISK $path: only ${free}% free (limit ${min_free}%)"
done

# 5. Database based checks (skipped if Postgres itself is down, already reported).
if lag="$(psql_q "SELECT coalesce(extract(epoch FROM now() - max(fetched_at))/60, 999999)::int FROM raw_posts")" && [ -n "$lag" ]; then
  [ "$lag" -gt "${INGEST_MAX_LAG_MIN:-300}" ] && add "INGESTION LAG: newest post fetched ${lag} min ago (limit ${INGEST_MAX_LAG_MIN:-300})"
  pending="$(psql_q "SELECT count(*) FROM raw_posts WHERE status = 'pending'")"
  [ "${pending:-0}" -gt "${QUEUE_MAX_PENDING:-2000}" ] && add "QUEUE DEPTH: ${pending} posts pending (limit ${QUEUE_MAX_PENDING:-2000})"
  llm="$(psql_q "SELECT coalesce(sum(cost_usd), 0)::numeric(10,2) FROM llm_usage WHERE called_at >= date_trunc('day', now())")"
  if [ -n "$llm" ] && awk -v a="$llm" -v b="${LLM_DAILY_ALERT_USD:-2}" 'BEGIN{exit !(a>b)}'; then
    add "MODEL COST TODAY: ${llm} USD (limit ${LLM_DAILY_ALERT_USD:-2})"
  fi
  clip="$(psql_q "SELECT count(*) FROM offer_images WHERE clip_emb IS NOT NULL AND created_at >= date_trunc('day', now())")"
  [ "${clip:-0}" -gt "${CLIP_DAILY_ALERT_COUNT:-5000}" ] && add "CLIP VECTORS TODAY: ${clip} new photos embedded (limit ${CLIP_DAILY_ALERT_COUNT:-5000})"
fi

# 6. Backup freshness: a backup file newer than 26 h.
if ! find "${BACKUP_DIR:-/var/backups/lguitou}" -maxdepth 1 -name 'lguitou-*.dump.age' -mmin -1560 2>/dev/null | grep -q .; then
  add "BACKUP: no backup file in the last 26 h"
fi

if [ "${#problems[@]}" -eq 0 ]; then
  echo "ok $(date -u +%FT%TZ)"
  exit 0
fi

msg="Lguitou ALERT $(date -u +%FT%TZ)"$'\n'"$(printf '%s\n' "${problems[@]}")"
printf '%s\n' "$msg"

# Alert at most once per hour for the same text.
mkdir -p "$STATE_DIR"
sum="$(printf '%s' "${problems[*]}" | sha256sum | cut -c1-16)"
last_file="$STATE_DIR/last_alert"
now="$(date +%s)"
if [ -f "$last_file" ] && read -r last_sum last_ts < "$last_file" && [ "$last_sum" = "$sum" ] && [ $((now - last_ts)) -lt 3600 ]; then
  exit 1
fi
echo "$sum $now" > "$last_file"

if [ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${TELEGRAM_CHAT_ID:-}" ]; then
  curl -fsS --max-time 10 -o /dev/null "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=${msg}" || echo "healthcheck: telegram send failed" >&2
fi
if [ -n "${ALERT_WEBHOOK_URL:-}" ]; then
  json="$(printf '%s' "$msg" | sed -e ':a;N;$!ba;s/\\/\\\\/g;s/"/\\"/g;s/\n/\\n/g')"
  curl -fsS --max-time 10 -o /dev/null -H 'Content-Type: application/json' -d "{\"text\": \"${json}\"}" "$ALERT_WEBHOOK_URL" || echo "healthcheck: webhook send failed" >&2
fi
exit 1
