#!/usr/bin/env bash
# Restore a backup made by scripts/backup.sh into the running db container.
#
#   ./scripts/restore.sh backups/microblog_2026-12-03_031500.sql.gz
#
# WARNING: replaces the current contents of the database.
set -euo pipefail

if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
    echo "usage: $0 <backup.sql.gz>" >&2
    exit 1
fi

cd "$(dirname "$0")/.."
gzip -t "$1"
gunzip -c "$1" | docker compose exec -T db sh -c \
    'psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 --quiet'
echo "Restored from $1"
