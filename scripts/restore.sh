#!/usr/bin/env bash
# Restore a backup made by scripts/backup.sh into the running db container.
#
#   ./scripts/restore.sh backups/microblog_2026-12-03_031500.sql.gz              # the working database
#   ./scripts/restore.sh backups/microblog_2026-12-03_031500.sql.gz restore_test # a NEW database, for a check
#
# WARNING: without the second argument the current contents of the working database are replaced.
# With it, the database is created first and the command fails if it already exists.
set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ] || [ ! -f "$1" ]; then
    echo "usage: $0 <backup.sql.gz> [new_database_name]" >&2
    exit 1
fi
target="${2:-}"

cd "$(dirname "$0")/.."
gzip -t "$1"
if [ -n "$target" ]; then
    docker compose exec -T db sh -c 'createdb --username "$POSTGRES_USER" "$1"' sh "$target"
fi
gunzip -c "$1" | docker compose exec -T db sh -c \
    'psql --username "$POSTGRES_USER" --dbname "${1:-$POSTGRES_DB}" --set ON_ERROR_STOP=1 --quiet' \
    sh "$target"
if [ -z "$target" ]; then
    # The dump has no owners: give the tables back to the migration role if docs/roles.sql was applied.
    docker compose exec -T db sh -c 'psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --quiet' <<'SQL'
DO $$
DECLARE t record;
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'microblog_owner') THEN
        FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
            EXECUTE format('ALTER TABLE public.%I OWNER TO microblog_owner', t.tablename);
        END LOOP;
    END IF;
END $$;
SQL
fi
echo "Restored from $1 into ${target:-the working database}"
