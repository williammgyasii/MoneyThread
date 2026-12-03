#!/usr/bin/env bash
# Calls the live health check through Cloudflare Access with the smoke-check service token.
# Usage: SMOKE_CHECK_CLIENT_ID=… SMOKE_CHECK_CLIENT_SECRET=… scripts/smoke-check.sh https://app.moneythread.org
set -euo pipefail

url="${1:?usage: smoke-check.sh <base-url>}/api/health"
attempts="${SMOKE_CHECK_ATTEMPTS:-12}"

for attempt in $(seq 1 "$attempts"); do
  body=$(curl -sS --max-time 30 \
    -H "CF-Access-Client-Id: ${SMOKE_CHECK_CLIENT_ID:?}" \
    -H "CF-Access-Client-Secret: ${SMOKE_CHECK_CLIENT_SECRET:?}" \
    "$url" || true)
  if [[ "$body" == '{"ok":true,"database":"up"}' ]]; then
    echo "Smoke check passed on attempt $attempt: $body"
    exit 0
  fi
  echo "Attempt $attempt/$attempts: not healthy yet (${body:0:80})"
  sleep 10
done

echo "Smoke check failed: $url never reported the database up" >&2
exit 1
