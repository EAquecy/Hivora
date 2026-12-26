#!/bin/sh
# Bring the database up to date, then serve. The check keeps later starts quick.
set -e
if ! python manage.py migrate --check >/dev/null 2>&1; then
    python manage.py migrate --no-input
    python manage.py createcachetable
fi
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-80}" --workers 1 --threads 8 --timeout 120 --access-logfile -
