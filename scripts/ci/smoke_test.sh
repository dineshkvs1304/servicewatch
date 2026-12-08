#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd
)"

cd "$PROJECT_ROOT"

if [[ "${APP_ENV:-}" != "testing" ]]; then
    echo "Smoke tests require the testing environment."
    exit 1
fi

python -m scripts.ci.verify_database

mkdir -p reports/ci

BASE_URL="http://127.0.0.1:18000"

python -m uvicorn app.main:app \
    --host 127.0.0.1 \
    --port 18000 \
    > reports/ci/application.log 2>&1 &

APP_PID=$!

cleanup() {
    kill "$APP_PID" 2>/dev/null || true
    wait "$APP_PID" 2>/dev/null || true
}

trap cleanup EXIT

READY=false

for attempt in $(seq 1 30); do
    if curl --fail --silent \
        --max-time 2 \
        "$BASE_URL/ready" > /dev/null; then
        READY=true
        break
    fi

    if ! kill -0 "$APP_PID" 2>/dev/null; then
        echo "Application exited unexpectedly."
        cat reports/ci/application.log
        exit 1
    fi

    sleep 1
done

if [[ "$READY" != "true" ]]; then
    echo "Application readiness check failed."
    cat reports/ci/application.log
    exit 1
fi

check_status() {
    local expected="$1"
    local name="$2"

    shift 2

    local actual

    actual="$(
        curl --silent --show-error \
            --max-time 15 \
            --output /dev/null \
            --write-out '%{http_code}' \
            "$@"
    )"

    if [[ "$actual" != "$expected" ]]; then
        echo "FAIL: $name expected=$expected actual=$actual"
        exit 1
    fi

    echo "PASS: $name HTTP $actual"
}

check_status 200 "Application root" \
    "$BASE_URL/"

check_status 200 "Health endpoint" \
    "$BASE_URL/health"

check_status 200 "Database readiness" \
    "$BASE_URL/ready"

check_status 401 "Protected API without credentials" \
    "$BASE_URL/api/v1/services"

check_status 200 "Authenticated service inventory" \
    -u "ci-operator:$CI_OPERATOR_PASSWORD" \
    "$BASE_URL/api/v1/services"

check_status 200 "Authenticated dashboard" \
    -u "ci-operator:$CI_OPERATOR_PASSWORD" \
    "$BASE_URL/dashboard"

check_status 200 "Viewer read access" \
    -u "ci-viewer:$CI_VIEWER_PASSWORD" \
    "$BASE_URL/api/v1/operations/overview"

check_status 403 "Viewer modification denied" \
    -u "ci-viewer:$CI_VIEWER_PASSWORD" \
    -H "Content-Type: application/json" \
    -d '{}' \
    "$BASE_URL/api/v1/incidents/999999/acknowledge"

check_status 404 "Operator reaches incident handler" \
    -u "ci-operator:$CI_OPERATOR_PASSWORD" \
    -H "Content-Type: application/json" \
    -d '{}' \
    "$BASE_URL/api/v1/incidents/999999/acknowledge"

check_status 200 "OpenAPI documentation" \
    -u "ci-operator:$CI_OPERATOR_PASSWORD" \
    "$BASE_URL/openapi.json"

echo "All 10 application smoke checks passed."
