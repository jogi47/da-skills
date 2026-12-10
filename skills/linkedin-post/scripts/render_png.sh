#!/usr/bin/env bash
# Renders an SVG to a PNG of the same name with headless Chrome; LinkedIn does not accept SVG.
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "usage: render_png.sh <image.svg> [size]" >&2
  exit 2
fi

svg="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
size="${2:-1200}"
png="${svg%.svg}.png"

chrome=""
for c in \
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" \
  "/Applications/Chromium.app/Contents/MacOS/Chromium" \
  "$(command -v google-chrome 2>/dev/null || true)" \
  "$(command -v chromium 2>/dev/null || true)"; do
  if [ -n "$c" ] && [ -x "$c" ]; then chrome="$c"; break; fi
done
if [ -z "$chrome" ]; then
  echo "No Chrome, Edge or Chromium found." >&2
  exit 1
fi

rm -f "$png"
"$chrome" --headless --disable-gpu --hide-scrollbars \
  --window-size="$size,$size" --force-device-scale-factor=1 \
  --screenshot="$png" "file://$svg" >/dev/null 2>&1 || true

if [ ! -s "$png" ]; then
  echo "Render failed: $png was not written." >&2
  exit 1
fi
echo "$png"
