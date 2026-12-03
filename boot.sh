#!/bin/sh
# Container entrypoint: apply database migrations, optionally seed demo data, start gunicorn.
set -e

attempt=0
until flask db upgrade; do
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
