#!/bin/sh
# Container entrypoint: apply database migrations, optionally seed demo data, start gunicorn.
# Migrations run as the schema owner (MIGRATE_DATABASE_URL) when it is set; the application itself
# connects with DATABASE_URL, which may be a role without DDL rights (docs/roles.sql).
set -e

migrate() {
    DATABASE_URL="${MIGRATE_DATABASE_URL:-$DATABASE_URL}" flask db upgrade
}

attempt=0
until migrate; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 10 ]; then
        echo "Database is not reachable or the migration failed; giving up." >&2
        exit 1
    fi
    echo "flask db upgrade failed (attempt $attempt of 10), retrying in 3 s..." >&2
    sleep 3
done

if [ "${SEED_ON_START:-0}" = "1" ]; then
    flask seed
fi

exec gunicorn \
    --bind "${GUNICORN_BIND:-0.0.0.0:8000}" \
    --workers "${GUNICORN_WORKERS:-2}" \
    --access-logfile - \
    --error-logfile - \
    microblog:app
