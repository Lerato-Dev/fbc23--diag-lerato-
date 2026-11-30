#!/bin/sh
# Runs every time the api container starts.
# set -e: stop at the first failing command, so the API never starts on a broken schema.
set -e

echo "Applying database migrations..."
alembic upgrade head

if [ "${SEED_ON_STARTUP:-false}" = "true" ]; then
  echo "Seeding demo data..."
  python -m scripts.seed
fi

echo "Starting the API on port 8000..."
# exec replaces this shell with uvicorn, so Docker's stop signal reaches uvicorn directly.
# --no-access-log: our own middleware already logs every request.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
