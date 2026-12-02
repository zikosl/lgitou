#!/usr/bin/env bash
# Nightly encrypted PostgreSQL backup. Run by lguitou-backup.timer (or cron), see README.md.
#   backup.sh            dump, encrypt, checksum, prune old files, copy off-server
# Needs on the host: docker, age, and rclone (only when BACKUP_RCLONE_REMOTE is set).
# Exit code 0 only when the local file is complete AND (if configured) the off-server copy worked.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-/etc/lguitou/env.prod}"
COMPOSE=(docker compose -f "$HERE/docker-compose.prod.yml" --env-file "$ENV_FILE")

[ -r "$ENV_FILE" ] || { echo "backup: cannot read $ENV_FILE" >&2; exit 1; }
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
export ENV_FILE

BACKUP_DIR="${BACKUP_DIR:-/var/backups/lguitou}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
: "${BACKUP_AGE_RECIPIENT:?Set BACKUP_AGE_RECIPIENT (age public key) in the env file}"
command -v age >/dev/null || { echo "backup: age is not installed" >&2; exit 1; }

umask 077
mkdir -p "$BACKUP_DIR"
stamp="$(date +%Y%m%d-%H%M%S)"
final="$BACKUP_DIR/lguitou-$stamp.dump.age"
tmp="$final.partial"
trap 'rm -f "$tmp"' EXIT

echo "backup: dumping ${POSTGRES_DB:-lguitou}"
# Custom format (-Fc): compressed, restorable table by table. The plain dump never touches the disk.
"${COMPOSE[@]}" exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-lguitou}" -d "${POSTGRES_DB:-lguitou}" -Fc --no-owner \
  | age -r "$BACKUP_AGE_RECIPIENT" -o "$tmp"

# A dump that is nearly empty means pg_dump failed half way: refuse it.
size="$(stat -c %s "$tmp")"
if [ "$size" -lt 1024 ]; then
  echo "backup: file too small ($size bytes), refusing" >&2
  exit 1
fi
mv "$tmp" "$final"
(cd "$BACKUP_DIR" && sha256sum "$(basename "$final")" > "$(basename "$final").sha256")
echo "backup: wrote $final ($size bytes)"

# Retention: local files older than N days.
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'lguitou-*.dump.age*' -mtime "+$RETENTION_DAYS" -print -delete

# Off-server copy. Without it a disk or provider loss takes the backups too.
if [ -n "${BACKUP_RCLONE_REMOTE:-}" ]; then
  command -v rclone >/dev/null || { echo "backup: rclone is not installed" >&2; exit 1; }
  rclone copy "$final" "$BACKUP_RCLONE_REMOTE" --quiet
  rclone copy "$final.sha256" "$BACKUP_RCLONE_REMOTE" --quiet
  rclone delete "$BACKUP_RCLONE_REMOTE" --min-age "${RETENTION_DAYS}d" --include 'lguitou-*.dump.age*' --quiet
  echo "backup: copied off-server to $BACKUP_RCLONE_REMOTE"
else
  echo "backup: WARNING no BACKUP_RCLONE_REMOTE, backup is on this server only" >&2
fi
