#!/usr/bin/env python3
"""Commit ledger for a release: every commit between the live and release refs gets a row,
and every row must say which feature it belongs to or why it is left out.

  commit_ledger.py init --repo backend=/path/to/repo:origin/main..origin/stag [--repo ...] --out ledger.md
  commit_ledger.py check ledger-*.md

Give each repo its own ledger file when several agents fill them at once; check reads them all.

init writes one Markdown table per repo with an empty Feature column. Fill it with a feature
name (the same name for every commit of that feature) or with "skip: <reason>". check fails
(exit 2) while any row is empty, and prints the features with their commit counts, which is the
list the documents must cover. init refuses to overwrite an existing ledger; use --add to append
commits that are not in it yet, for example after new commits land on the release branch.
"""
import argparse
import re
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path

ROW = re.compile(r"^\|\s*`([0-9a-f]{7,40})`\s*\|(.*)\|\s*$")


def commits(path, rng):
    out = subprocess.run(
        ["git", "-C", path, "log", "--no-merges", "--reverse",
         "--format=%h%x1f%ad%x1f%s", "--date=short", rng],
        capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"git log failed in {path} for {rng}: {out.stderr.strip()}")
    rows = []
    for line in out.stdout.splitlines():
        sha, date, subject = line.split("\x1f", 2)
        rows.append((sha, date, subject.replace("|", "/")))
    return rows


def parse_repo(spec):
    m = re.match(r"^([^=]+)=(.+):([^:]+\.\.[^:]+)$", spec)
    if not m:
        sys.exit(f"--repo must be name=path:live..release, got {spec!r}")
    return m.group(1), m.group(2), m.group(3)


def known_shas(text):
    return {m.group(1) for line in text.splitlines() if (m := ROW.match(line))}


def table(name, rng, rows):
    lines = [f"## {name} ({rng}, {len(rows)} commits)", "",
             "| SHA | Date | Subject | Feature or skip: reason |", "|---|---|---|---|"]
    lines += [f"| `{sha}` | {date} | {subject} | |" for sha, date, subject in rows]
    return "\n".join(lines) + "\n"


def init(args):
    out = Path(args.out)
    existing = out.read_text(encoding="utf-8") if out.exists() else ""
    if existing and not args.add:
        sys.exit(f"{out} exists. Pass --add to append new commits, or choose another file.")
    seen = known_shas(existing)
    parts = [] if existing else ["# Commit ledger\n",
                                 "Every commit gets a feature name or `skip: <reason>`.\n"]
    total = 0
    for spec in args.repo:
        name, path, rng = parse_repo(spec)
        rows = [r for r in commits(path, rng) if r[0] not in seen]
        total += len(rows)
        if rows:
            parts.append(table(name, rng, rows))
    with out.open("a", encoding="utf-8") as f:
        f.write(("\n" if existing else "") + "\n".join(parts))
    print(f"{out}: {total} new commits")


def check(args):
    empty, features, skips = [], Counter(), Counter()
    order = OrderedDict()
    for ledger in args.ledger:
        text = Path(ledger).read_text(encoding="utf-8")
        for n, line in enumerate(text.splitlines(), 1):
            m = ROW.match(line)
            if not m:
                continue
            where = f"{Path(ledger).name}:{n}"
            cells = [c.strip() for c in m.group(2).split("|")]
            value = cells[-1] if cells else ""
            if not value:
                empty.append((where, m.group(1), cells[1] if len(cells) > 1 else ""))
            elif value.lower().startswith("skip"):
                skips[value.split(":", 1)[-1].strip() or "no reason"] += 1
                if ":" not in value or not value.split(":", 1)[1].strip():
                    empty.append((where, m.group(1), "skip has no reason"))
            else:
                features[value] += 1
                order.setdefault(value, None)
    rows = sum(features.values()) + sum(skips.values())
    print(f"{rows} commits: {sum(features.values())} in {len(features)} features, "
          f"{sum(skips.values())} skipped")
    print("\nFeatures (each must appear in the documents or be named as left out):")
    for f in order:
        print(f"  {features[f]:4}  {f}")
    print("\nSkipped, by reason:")
    for reason, count in skips.most_common():
        print(f"  {count:4}  {reason}")
    if empty:
        print(f"\n{len(empty)} rows not done:")
        for where, sha, subject in empty[:40]:
            print(f"  {where}: {sha} {subject}")
        if len(empty) > 40:
            print(f"  ... and {len(empty) - 40} more")
        sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("init")
    a.add_argument("--repo", action="append", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--add", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("ledger", nargs="+")
    args = ap.parse_args()
    init(args) if args.cmd == "init" else check(args)


if __name__ == "__main__":
    main()
