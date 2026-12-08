#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd
)"

cd "$PROJECT_ROOT"

source scripts/ci/environment.sh

mkdir -p reports/ci

echo "========================================"
echo "SERVICEWATCH LOCAL CI"
echo "========================================"

echo ""
echo "[1/9] Database isolation"

python -m scripts.ci.verify_database

echo ""
echo "[2/9] Dependency consistency"

python -m pip check

echo ""
echo "[3/9] Database migrations"

alembic upgrade head
alembic check

echo ""
echo "[4/9] Infrastructure fixtures"

bash scripts/ci/prepare_fixture.sh

python -m scripts.seed

echo ""
echo "[5/9] Automated quality gate"

python -m scripts.quality_gate \
    --coverage-threshold 85

echo ""
echo "[6/9] Application smoke tests"

bash scripts/ci/smoke_test.sh

echo ""
echo "[7/9] Build release package"

python -m scripts.build_package \
    --version 0.1.0

echo ""
echo "[8/9] Verify release package"

python -m scripts.verify_package \
    dist/servicewatch-0.1.0.tar.gz

echo ""
echo "[9/9] Generate engineering reports"

python -m scripts.test_summary
python -m scripts.project_metrics

echo ""
echo "========================================"
echo "LOCAL CI COMPLETED SUCCESSFULLY"
echo "========================================"
