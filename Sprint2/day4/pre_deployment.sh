#!/bin/sh
set -eu

missing=0
for name in REDIS_URL ; do
    value=$(printenv "$name" 2>/dev/null || true)
    if [ -z "$value" ]; then
        echo "==> [PRE-DEPLOYMENT ERROR] Required environment variable is missing or empty: $name" >&2
        missing=1
    fi
done

if [ "$missing" -ne 0 ]; then
    exit 1
fi

echo "==> [PRE-DEPLOYMENT] Checking Secrets Manager, database, and Redis connectivity..."
exec python /app/pre_deployment.py
