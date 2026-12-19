#!/usr/bin/env bash
# Opens a free Cloudflare quick tunnel to the local API (cli.py serve) and points the hosted web app
# at it by updating server.json on the gh-pages branch. Keep this running; Ctrl+C closes the tunnel.
# Needs: cloudflared, gh (signed in). Usage: bash scripts/web_tunnel.sh [owner/repo]
set -euo pipefail
REPO="${1:-Aboood775/galactik-football}"
CF="${CLOUDFLARED:-cloudflared}"
command -v "$CF" >/dev/null || CF="/c/Program Files (x86)/cloudflared/cloudflared.exe"
LOG="$(mktemp)"

"$CF" tunnel --no-autoupdate --url http://127.0.0.1:8000 >"$LOG" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null' EXIT

URL=""
for _ in $(seq 1 30); do
  URL="$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$LOG" | head -1 || true)"
  [ -n "$URL" ] && break
  sleep 2
done
[ -n "$URL" ] || { cat "$LOG"; echo "no tunnel URL"; exit 1; }
echo "tunnel: $URL"

SHA="$(gh api "repos/$REPO/contents/server.json?ref=gh-pages" --jq .sha 2>/dev/null || true)"
BODY="$(printf '{"api_url": "%s"}\n' "$URL" | base64 | tr -d '\n')"
gh api -X PUT "repos/$REPO/contents/server.json" -f message="Point web app at $URL" \
  -f branch=gh-pages -f content="$BODY" ${SHA:+-f sha="$SHA"} --jq .commit.sha >/dev/null
echo "server.json updated; the page picks it up within a minute or two"
wait $PID
