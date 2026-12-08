#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd
)"

cd "$PROJECT_ROOT"

set -a
source config/ci.env
set +a

export SECURITY_OPERATOR_PASSWORD_HASH="$(
    python - <<'PY'
from app.core.security import hash_password

print(hash_password("ci-operator-test-password"))
PY
)"

export SECURITY_VIEWER_PASSWORD_HASH="$(
    python - <<'PY'
from app.core.security import hash_password

print(hash_password("ci-viewer-test-password"))
PY
)"

export CI_OPERATOR_PASSWORD="ci-operator-test-password"
export CI_VIEWER_PASSWORD="ci-viewer-test-password"

echo "CI environment configured."
echo "Application environment: $APP_ENV"
echo "Automated recovery: $RECOVERY_ENABLED"
