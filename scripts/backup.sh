#!/usr/bin/env bash
# Dated logical backup of the PostgreSQL container (pg_dump -> gzip) with retention.
#
#   ./scripts/backup.sh                 # backups/microblog_YYYY-MM-DD_HHMMSS.sql.gz
#   BACKUP_DIR=/srv/backups KEEP_DAYS=30 ./scripts/backup.sh
#
# Run it from cron, e.g.:  15 3 * * *  cd /srv/microblog && ./scripts/backup.sh
set -euo pipefail

cd "$(dirname "$0")/.."
BACKUP_DIR="${BACKUP_DIR:-backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date +%Y-%m-%d_%H%M%S)"
TARGET="$BACKUP_DIR/microblog_${STAMP}.sql.gz"

mkdir -p "$BACKUP_DIR"
trap 'rm -f "$TARGET.partial"' EXIT

# Credentials come from the db container's own environment, so nothing is read from .env here.
# --clean --if-exists makes the dump restorable over an existing database.
docker compose exec -T db sh -c \
    'pg_dump --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --no-owner --clean --if-exists' \
    | gzip -9 > "$TARGET.partial"

gzip -t "$TARGET.partial"          # the archive must be readable
mv "$TARGET.partial" "$TARGET"
chmod 600 "$TARGET"                # the dump contains password hashes

find "$BACKUP_DIR" -name 'microblog_*.sql.gz' -type f -mtime +"$KEEP_DAYS" -delete
echo "Backup written: $TARGET ($(du -h "$TARGET" | cut -f1))"
