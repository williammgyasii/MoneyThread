#!/usr/bin/env bash
# The API on this laptop against prod-copy: Plaid production, so Refresh syncs the real banks into the copy.
# Linking and unlinking are refused (LOCK_BANK_LINKS in wrangler.jsonc, env prodcopy).
# `npm run dev:prod-copy`; expects infra.env already sourced (README, "Run locally").
set -euo pipefail
cd "$(dirname "$0")/.."

: "${PLAID_SECRET_PRODUCTION:?source ~/.config/moneythread/infra.env first}"
: "${TOKEN_ENCRYPTION_KEY_PRODUCTION:?source ~/.config/moneythread/infra.env first}"

# Wrangler reads .env.<env> over .env; it is gitignored and only lives while the API runs.
secrets=.env.prodcopy
proxy_port=25433  # not 154xx: the Deliver Early Aspire stack listens there
wrangler_pid=
proxy_pid=
stop() {
  [ -n "$wrangler_pid" ] && kill "$wrangler_pid" 2>/dev/null || true
  [ -n "$proxy_pid" ] && kill "$proxy_pid" 2>/dev/null || true
  rm -f "$secrets"
}
trap stop EXIT INT TERM

# The Worker can't do TLS to the database locally, so it talks plain Postgres to a proxy on 127.0.0.1 that does.
neon_uri="$(uv run python scripts/neon_branch.py uri)"
neon_host="$(uv run python -c 'import sys, urllib.parse as u; print(u.urlsplit(sys.argv[1]).hostname)' "$neon_uri")"
uv run python scripts/pg_tls_proxy.py "$neon_host" "$proxy_port" &
proxy_pid=$!
CLOUDFLARE_HYPERDRIVE_LOCAL_CONNECTION_STRING_HYPERDRIVE="$(uv run python -c '
import sys, urllib.parse as u
s = u.urlsplit(sys.argv[1])
print(s._replace(netloc=f"{s.username}:{s.password}@127.0.0.1:{sys.argv[2]}", query="sslmode=disable").geturl())
' "$neon_uri" "$proxy_port")"
export CLOUDFLARE_HYPERDRIVE_LOCAL_CONNECTION_STRING_HYPERDRIVE

umask 077
printf 'PLAID_SECRET=%s\nTOKEN_ENCRYPTION_KEY=%s\n' "$PLAID_SECRET_PRODUCTION" "$TOKEN_ENCRYPTION_KEY_PRODUCTION" > "$secrets"

uv run pywrangler dev --env prodcopy &
wrangler_pid=$!
wait "$wrangler_pid"
