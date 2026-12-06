#!/usr/bin/env bash
# Idempotent deploy for the single VPS: backup check, pull, build, migrate, up, healthcheck, rollback.
#   deploy.sh              deploy origin/main (or $DEPLOY_REF)
#   deploy.sh --rollback   go back to the previous images (database migrations are NOT undone)
# Safe to run twice: when nothing changed it rebuilds from cache and restarts nothing.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
export ENV_FILE="${ENV_FILE:-/etc/lguitou/env.prod}"
STATE_DIR="${STATE_DIR:-/var/lib/lguitou}"
REF="${DEPLOY_REF:-main}"
compose() { docker compose -f "$HERE/docker-compose.prod.yml" --env-file "$ENV_FILE" "$@"; }

[ -r "$ENV_FILE" ] || { echo "deploy: cannot read $ENV_FILE (copy .env.prod.example there)" >&2; exit 1; }
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
: "${DOMAIN:?DOMAIN empty in $ENV_FILE}"
: "${AUTH_HMAC_KEY:?AUTH_HMAC_KEY empty in $ENV_FILE}"
[ "${#AUTH_HMAC_KEY}" -ge 32 ] || { echo "deploy: AUTH_HMAC_KEY must be 32+ characters" >&2; exit 1; }
mkdir -p "$STATE_DIR"

healthy() {
  # Through the real path: Caddy -> web -> api. Retries while containers warm up.
  for _ in $(seq 1 30); do
    if curl -fsS --max-time 5 --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/api/health" 2>/dev/null | grep -q '"ok"'; then
      return 0
    fi
    sleep 4
  done
  return 1
}

if [ "${1:-}" = "--rollback" ]; then
  prev="$(cat "$STATE_DIR/previous_tag" 2>/dev/null || true)"
  [ -n "$prev" ] || { echo "deploy: no previous tag recorded" >&2; exit 1; }
  echo "deploy: rolling back to $prev"
  IMAGE_TAG="$prev" compose up -d --no-build --wait
  echo "$prev" > "$STATE_DIR/current_tag"
  healthy && echo "deploy: rollback OK" || { echo "deploy: rollback unhealthy, see runbook server-down" >&2; exit 1; }
  exit 0
fi

# Rule: nothing goes to production without a backup taken the same day.
today="$(date +%Y%m%d)"
if ! compgen -G "${BACKUP_DIR:-/var/backups/lguitou}/lguitou-$today-*.dump.age" >/dev/null; then
  echo "deploy: no backup today, taking one now"
  "$HERE/backup.sh"
fi

cd "$REPO"
old_tag="$(cat "$STATE_DIR/current_tag" 2>/dev/null || echo none)"
git fetch --quiet origin
git checkout --quiet "$REF"
git merge --ff-only --quiet "origin/$REF"
export IMAGE_TAG
IMAGE_TAG="$(git rev-parse --short=12 HEAD)"

if [ "$old_tag" = "$IMAGE_TAG" ] && compose ps --status running --quiet api | grep -q .; then
  echo "deploy: $IMAGE_TAG already running, checking health only"
  healthy && { echo "deploy: OK"; exit 0; }
fi

echo "deploy: building $IMAGE_TAG (previous: $old_tag)"
compose build --pull
compose up -d --wait postgres redis
# Migrations are forward-only and idempotent (applied versions are skipped).
compose run --rm --no-deps admin python -m lguitou_api.db.migrate
compose run --rm --no-deps admin python -m lguitou_api.db.seed
# Grants of the running services, rebuilt after every migration.
compose run --rm --no-deps admin python -m lguitou_api.db.roles
echo "$old_tag" > "$STATE_DIR/previous_tag"
compose up -d --remove-orphans --wait

if healthy; then
  echo "$IMAGE_TAG" > "$STATE_DIR/current_tag"
  docker image prune -f --filter "until=336h" >/dev/null
  echo "deploy: OK $IMAGE_TAG"
else
  echo "deploy: UNHEALTHY after $IMAGE_TAG" >&2
  if [ "$old_tag" != "none" ] && docker image inspect "lguitou-app:$old_tag" >/dev/null 2>&1; then
    echo "deploy: automatic rollback to $old_tag" >&2
    IMAGE_TAG="$old_tag" compose up -d --no-build --wait || true
    healthy && echo "deploy: rolled back, site is up on $old_tag" >&2
  fi
  exit 1
fi
