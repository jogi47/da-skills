#!/usr/bin/env python3
"""Build a release pack: release notes and a checklist as two independent Tappable PDFs.

Checks first that neither Markdown file refers to the other, then builds each through the
tappable-doc skill's build_doc.py, which runs the writing-standard check and never overwrites.
"""
import argparse
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
BUILD_DOC = SKILLS / "tappable-doc" / "scripts" / "build_doc.py"

ANY_DOC = [
    r"\b(other|companion|accompanying|separate|attached) (document|pdf|file)\b",
    r"\bsee (the )?(attached|enclosed)\b",
]
NOTES_MUST_NOT = ANY_DOC + [
    r"\bcheck ?list\b",
    r"\bsteps? \d+\.\d+",
    r"\bopen questions?\b",
]
CHECKLIST_MUST_NOT = ANY_DOC + [
    r"\brelease notes?\b",
    r"\bwhat'?s new\b",
]


def body_lines(path: Path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    in_fence = False
    for n, line in enumerate(lines[start:], start=start + 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield n, line


def cross_references(path: Path, patterns):
    found = []
    for n, line in body_lines(path):
        for pat in patterns:
            m = re.search(pat, line, re.IGNORECASE)
            if m:
                found.append((n, m.group(0), line.strip()))
    return found


def build_command():
    if importlib.util.find_spec("markdown") is not None:
        return [sys.executable, str(BUILD_DOC)]
    if shutil.which("uv"):
        return ["uv", "run", "--quiet", "--with", "markdown", "python", str(BUILD_DOC)]
    sys.exit("Needs the Python markdown package or uv. Install one and run again.")


def newest(out_dir: Path, base: str):
    pdfs = sorted(out_dir.glob(f"{base}-v*.pdf"),
                  key=lambda p: int(re.search(r"-v(\d+)\.pdf$", p.name).group(1)))
    return pdfs[-1] if pdfs else None


def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--notes", type=Path, help="Release notes Markdown")
    ap.add_argument("--checklist", type=Path, help="Checklist Markdown")
    ap.add_argument("--out", type=Path, required=True, help="Folder for the PDFs")
    ap.add_argument("--name", required=True, help='Product and version, e.g. "Clubmatch 2.4"')
    ap.add_argument("--only", choices=["notes", "checklist"], help="Build one document")
    ap.add_argument("--check-only", action="store_true", help="Run the independence check and stop")
    ap.add_argument("--keep-html", action="store_true", help="Pass --keep-html to tappable-doc")
    args = ap.parse_args()

    docs = []
    if args.only != "checklist":
        if not args.notes:
            sys.exit("--notes is required unless --only checklist")
        docs.append(("notes", args.notes, f"{args.name} Release Notes", NOTES_MUST_NOT))
    if args.only != "notes":
        if not args.checklist:
            sys.exit("--checklist is required unless --only notes")
        docs.append(("checklist", args.checklist, f"{args.name} Checklist", CHECKLIST_MUST_NOT))

    for _, path, _, _ in docs:
        if not path.is_file():
            sys.exit(f"Not found: {path}")
    if not BUILD_DOC.is_file():
        sys.exit(f"tappable-doc is not installed beside this skill: {BUILD_DOC} is missing.")

    failed = False
    for kind, path, _, patterns in docs:
        hits = cross_references(path, patterns)
        for n, match, line in hits:
            print(f"{path.name}:{n}: refers to the other document ({match!r}): {line}")
        failed = failed or bool(hits)
    if failed:
        print("Each document must stand alone. Reword those lines and run again.")
        sys.exit(2)
    print("independence: ok")
    if args.check_only:
        return

    args.out.mkdir(parents=True, exist_ok=True)
    cmd = build_command()
    for kind, path, base, _ in docs:
        print(f"\n== {kind}: {path}")
        extra = ["--keep-html"] if args.keep_html else []
        result = subprocess.run(cmd + [str(path), "--out", str(args.out / base)] + extra)
        if result.returncode != 0:
            print(f"{kind}: build stopped (exit {result.returncode}).")
            sys.exit(result.returncode)
        pdf = newest(args.out, base)
        print(f"{kind}: {pdf}")


if __name__ == "__main__":
    main()
