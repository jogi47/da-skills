#!/usr/bin/env python3
"""Screenshot a long HTML page with headless Chrome and cut it into readable pieces.

    python3 -I render.py <page.html> <out-folder> [--height 16000] [--piece 4000] [--width 1200]

Headless Chrome ignores #anchors and clips at the window height, so this takes one tall screenshot
(16000 px covers most manuals; above about 25000 px Chrome can hang) and crops it with `sips` into
pieces of --piece px: part-0.png, part-1.png, ... Read each piece. If the last piece still shows page
content at its bottom edge, the page is taller than --height: run again with a larger height, or
make a scratch copy of the page without its first sections and render that.
"""
import argparse
import json
import os
import subprocess
import sys

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

parser = argparse.ArgumentParser()
parser.add_argument("page")
parser.add_argument("out")
parser.add_argument("--height", type=int, default=16000)
parser.add_argument("--piece", type=int, default=4000)
parser.add_argument("--width", type=int, default=1200)
args = parser.parse_args()

os.makedirs(args.out, exist_ok=True)
full = os.path.join(args.out, "full.png")
url = "file://" + os.path.abspath(args.page)
try:
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={args.width},{args.height}",
                    f"--screenshot={full}", url], capture_output=True, timeout=180, check=False)
except subprocess.TimeoutExpired:
    print(json.dumps({"ok": False, "error": "Chrome timed out; use a smaller --height"}))
    sys.exit(1)
if not os.path.exists(full):
    print(json.dumps({"ok": False, "error": "no screenshot written; is Chrome installed at " + CHROME + "?"}))
    sys.exit(1)
parts = []
for i, top in enumerate(range(0, args.height, args.piece)):
    part = os.path.join(args.out, f"part-{i}.png")
    height = min(args.piece, args.height - top)
    # sips ignores a crop that ends exactly on the image's bottom edge and returns the whole image,
    # so the last piece starts one pixel higher.
    # It also treats an offset of 0 as "no offset" and centres the crop, so the first piece starts at 1.
    offset = top - 1 if top + height >= args.height and top > 0 else max(top, 1)
    subprocess.run(["sips", "-c", str(height), str(args.width), "--cropOffset", str(offset), "0", full, "--out", part],
                   capture_output=True, check=False)
    parts.append(part)
print(json.dumps({"ok": True, "full": full, "parts": parts}, indent=2))
