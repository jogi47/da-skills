#!/usr/bin/env bash
# Passive security scan of one web origin.
#
#   passive_scan.sh https://example.com [out-dir]
#
# Sends the same handful of GET requests a normal visitor's browser would, and records the answers.
# It never sends credentials, never changes state and never probes an id. Read the output, then use the
# check list for the checks a script cannot make.

set -uo pipefail

BASE="${1:-}"
OUT="${2:-security-audit-evidence}"
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

if [ -z "$BASE" ]; then
  echo "usage: passive_scan.sh <base-url> [out-dir]" >&2
  exit 2
fi

BASE="${BASE%/}"
mkdir -p "$OUT"
HOST=$(printf '%s' "$BASE" | awk -F/ '{print $3}' | awk -F: '{print $1}')

say() { printf '%s\n' "$*" | tee -a "$OUT/scan.txt"; }
section() { printf '\n## %s\n' "$*" | tee -a "$OUT/scan.txt"; }

: > "$OUT/scan.txt"
say "target: $BASE"
say "host: $HOST"
say "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"

# --- headers on the main routes
section "headers"
for p in / /login /api/v1/health; do
  say "--- $p"
  curl -sS --max-time 20 -A "$UA" -o /dev/null -D - "$BASE$p" 2>&1 \
    | grep -viE '^(date|cf-ray|cf-cache-status|report-to|nel|alt-svc|etag|content-length):' \
    | tee -a "$OUT/scan.txt"
done

# --- TLS
section "tls"
say | openssl s_client -connect "$HOST:443" -servername "$HOST" 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName 2>/dev/null | tee -a "$OUT/scan.txt" || say "tls: openssl not available or handshake failed"

# --- well known files
section "well-known"
for p in robots.txt sitemap.xml .well-known/security.txt .well-known/change-password; do
  code=$(curl -sS --max-time 15 -A "$UA" -o /dev/null -w '%{http_code}' "$BASE/$p")
  say "$p -> $code"
done

# --- client bundle
section "bundle"
curl -sS --max-time 20 -A "$UA" "$BASE/" -o "$OUT/index.html" 2>/dev/null
grep -oE '(src|href)="[^"]+\.(js|css)"' "$OUT/index.html" 2>/dev/null | sed -E 's/.*="//;s/"$//' | sort -u > "$OUT/assets.txt"
say "assets found: $(wc -l < "$OUT/assets.txt" | tr -d ' ')"
mkdir -p "$OUT/js"
while read -r a; do
  case "$a" in
    http*) url="$a" ;;
    /*) url="$BASE$a" ;;
    *) url="$BASE/$a" ;;
  esac
  name=$(printf '%s' "$a" | tr '/' '_')
  curl -sS --max-time 25 -A "$UA" "$url" -o "$OUT/js/$name" 2>/dev/null
done < "$OUT/assets.txt"

section "source maps"
while read -r a; do
  case "$a" in *.js) ;; *) continue ;; esac
  case "$a" in http*) target="$a" ;; /*) target="$BASE$a" ;; *) target="$BASE/$a" ;; esac
  code=$(curl -sS --max-time 15 -A "$UA" -o /dev/null -w '%{http_code}' "$target.map")
  [ "$code" = "200" ] && say "PUBLISHED source map: $a.map"
done < "$OUT/assets.txt"

section "public keys and secret patterns (presence only)"
grep -ohE 'sb_publishable_[A-Za-z0-9_-]{10,}|phc_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|sk_(live|test)_[A-Za-z0-9]{6,}|service_role|BEGIN (RSA |EC )?PRIVATE KEY' "$OUT"/js/* 2>/dev/null | sed -E 's/^(.{12}).*/\1.../' | sort -u | tee -a "$OUT/scan.txt"
say "(values truncated; a publishable key, PostHog key or Azure client id is normal, a secret key or private key is not)"

section "api and third-party hosts seen in the bundle"
grep -ohE 'https://[a-z0-9.-]+\.[a-z]{2,}[a-zA-Z0-9/_.:-]*|/api/v[0-9][a-zA-Z0-9/_:.$-]*' "$OUT"/js/* 2>/dev/null \
  | sed -E 's/\$\{[^}]*\}/:x/g' | sort -u | head -120 | tee -a "$OUT/scan.txt"

section "cors"
for p in / /api/v1/health; do
  say "--- $p with Origin: https://evil.example"
  curl -sS --max-time 15 -A "$UA" -o /dev/null -D - -H 'Origin: https://evil.example' "$BASE$p" 2>&1 \
    | grep -iE '^access-control|^vary' | tee -a "$OUT/scan.txt" || true
done

say ""
say "done. evidence in $OUT/"
