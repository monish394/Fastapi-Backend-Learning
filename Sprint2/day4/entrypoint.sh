#!/bin/sh
set -eu

echo "==> [ENTRYPOINT] Running pre-deployment checks..."
/app/pre_deployment.sh

if [ "${SKIP_STARTUP_TESTS:-0}" != "1" ]; then
    echo "==> [ENTRYPOINT] Applying migrations to the isolated test database..."
    DATABASE_URL="$TEST_DATABASE_URL" alembic upgrade head

    echo "==> [ENTRYPOINT] Running the full test suite..."
    python -m pytest
else
    echo "==> [ENTRYPOINT] Skipping test DB migrations and startup test gate (SKIP_STARTUP_TESTS=1)..."
fi

echo "==> [ENTRYPOINT] Applying migrations to the application database..."
alembic upgrade head

echo "==> [ENTRYPOINT] Running idempotent database seed script..."
python -m app.database.seed

echo "==> [ENTRYPOINT] Pre-deployment checks passed. Starting service: $*"
exec "$@"
