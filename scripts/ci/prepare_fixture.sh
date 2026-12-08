#!/usr/bin/env bash

set -euo pipefail

if [[ "${APP_ENV:-}" != "testing" ]]; then
    echo "Fixture setup requires the testing environment."
    exit 1
fi

if [[ "${DEPLOYMENT_ROOT:-}" != "/tmp/servicewatch-ci-deployment" ]]; then
    echo "Unexpected deployment fixture path."
    exit 1
fi

mkdir -p "$DEPLOYMENT_ROOT/releases/0.0.0"

cat > "$DEPLOYMENT_ROOT/releases/0.0.0/index.html" <<'HTML'
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>ServiceWatch CI Fixture</title>
</head>
<body>
    <h1>ServiceWatch CI Deployment Fixture</h1>
</body>
</html>
HTML

cat > "$DEPLOYMENT_ROOT/releases/0.0.0/health.json" <<'JSON'
{
    "status": "healthy",
    "version": "0.0.0"
}
JSON

ln -sfn \
    "$DEPLOYMENT_ROOT/releases/0.0.0" \
    "$DEPLOYMENT_ROOT/current"

echo "CI deployment fixture prepared."
