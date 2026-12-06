#!/usr/bin/env bash
# Restore an encrypted backup made by backup.sh.
#   restore.sh --test FILE.dump.age [IDENTITY]    restore into a throwaway container, check, delete it.
#                                                 Safe: runs on any machine with docker + age.
#   restore.sh --live FILE.dump.age [IDENTITY]    replace the production database (asks to type its name).
# IDENTITY = path to the age private key file (default: $AGE_IDENTITY). The key is NOT kept on the server:
# run --test from the owner's machine after downloading the off-server copy.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mode="${1:-}"
file="${2:-}"
identity="${3:-${AGE_IDENTITY:-}}"
IMAGE="pgvector/pgvector:0.8.2-pg16"
# Tables that must exist and hold rows once the catalog is running. Adjust as the schema grows.
CHECK_TABLES=(channels raw_posts offers offer_images)

usage() { sed -n '2,7p' "${BASH_SOURCE[0]}" >&2; exit 2; }
[ "$mode" = "--test" ] || [ "$mode" = "--live" ] || usage
[ -f "$file" ] || { echo "restore: file not found: $file" >&2; exit 2; }
[ -f "$identity" ] || { echo "restore: age identity file needed (3rd argument or AGE_IDENTITY)" >&2; exit 2; }
command -v age >/dev/null || { echo "restore: age is not installed" >&2; exit 1; }

# Verify the checksum when the .sha256 file is next to the backup.
if [ -f "$file.sha256" ]; then
  (cd "$(dirname "$file")" && sha256sum -c "$(basename "$file").sha256") || { echo "restore: checksum mismatch" >&2; exit 1; }
fi

if [ "$mode" = "--test" ]; then
  name="lguitou-restore-test-$$"
  pw="$(head -c 18 /dev/urandom | od -An -tx1 | tr -d ' \n')"
  cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; }
  trap cleanup EXIT
  docker run -d --name "$name" -e POSTGRES_PASSWORD="$pw" -e POSTGRES_USER=lguitou -e POSTGRES_DB=lguitou \
    -e POSTGRES_INITDB_ARGS="--encoding=UTF8 --locale=en_US.utf8" "$IMAGE" >/dev/null
  echo "restore-test: waiting for the throwaway database"
  for _ in $(seq 1 60); do
    docker exec "$name" pg_isready -h 127.0.0.1 -U lguitou -d lguitou >/dev/null 2>&1 && break
    sleep 2
  done
  docker exec "$name" psql -U lguitou -d lguitou -v ON_ERROR_STOP=1 -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS pg_trgm;" >/dev/null
  age -d -i "$identity" "$file" | docker exec -i "$name" pg_restore -U lguitou -d lguitou --no-owner --no-privileges --exit-on-error
  echo "restore-test: restored, checking tables"
  fail=0
  for t in "${CHECK_TABLES[@]}"; do
    n="$(docker exec "$name" psql -U lguitou -d lguitou -Atc "SELECT count(*) FROM $t" 2>/dev/null || echo ERR)"
    echo "  $t: $n"
    { [ "$n" = "ERR" ] || [ "$n" = "0" ]; } && fail=1
  done
  if [ "$fail" -ne 0 ]; then
    echo "restore-test: FAILED (missing or empty table). Zero rows is normal only before the first collection." >&2
    exit 1
  fi
  echo "restore-test: OK $(date -u +%FT%TZ) $(basename "$file")"
  exit 0
fi

# --live
ENV_FILE="${ENV_FILE:-/etc/lguitou/env.prod}"
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
export ENV_FILE
COMPOSE=(docker compose -f "$HERE/docker-compose.prod.yml" --env-file "$ENV_FILE")
db="${POSTGRES_DB:-lguitou}"
echo "This REPLACES database '$db' on this server with $file."
printf "Type the database name to continue: "
read -r answer
[ "$answer" = "$db" ] || { echo "restore: cancelled"; exit 1; }
echo "restore: stopping api and worker"
"${COMPOSE[@]}" stop api worker web
"${COMPOSE[@]}" exec -T postgres psql -U "${POSTGRES_USER:-lguitou}" -d postgres -v ON_ERROR_STOP=1 \
  -c "DROP DATABASE IF EXISTS \"$db\" WITH (FORCE)" -c "CREATE DATABASE \"$db\""
"${COMPOSE[@]}" exec -T postgres psql -U "${POSTGRES_USER:-lguitou}" -d "$db" -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS pg_trgm;"
age -d -i "$identity" "$file" | "${COMPOSE[@]}" exec -T postgres pg_restore -U "${POSTGRES_USER:-lguitou}" -d "$db" --no-owner --no-privileges --exit-on-error
# The dump is restored without grants: rebuild those of the service roles.
"${COMPOSE[@]}" run --rm --no-deps admin python -m lguitou_api.db.roles
echo "restore: done, starting the stack"
"${COMPOSE[@]}" up -d
