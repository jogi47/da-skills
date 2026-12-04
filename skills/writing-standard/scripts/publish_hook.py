#!/usr/bin/env python3
"""Claude Code PreToolUse hook: block a publish while the page breaks a hard writing rule.

Checks the text about to go out through:
  mcp__claude-artifacts__publish_version   the "content" HTML
  mcp__claude-artifacts__edit_version      each edit's "new_text" (index.html, or a .html/.md path)
  mcp__claude-artifacts__publish_files     every .html/.htm/.md file in "files"
  Bash                                     client-page.sh publish|d1-publish <page>

Exit 2 with the findings on stderr blocks the call and shows them to Claude. Anything else exits 0.
The hook fails open: if it cannot parse the input or read a file, the publish goes ahead.
"""
import json
import re
import shlex
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_writing  # noqa: E402

PROSE_SUFFIXES = (".html", ".htm", ".md", ".markdown")
CLIENT_PAGE = re.compile(r"client-page\.sh\s+(?:d1-)?publish\b")


def kind_for(name):
    return "md" if name.lower().endswith((".md", ".markdown")) else "html"


def targets(event):
    """Yield (label, raw text, kind) for everything this tool call would publish."""
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    if tool.endswith("claude-artifacts__publish_version"):
        if data.get("content"):
            yield "artifact page", data["content"], "html"
    elif tool.endswith("claude-artifacts__edit_version"):
        path = data.get("path") or "index.html"
        if path.lower().endswith(PROSE_SUFFIXES):
            text = "\n".join(e.get("new_text", "") for e in data.get("edits") or [])
            if text.strip():
                yield f"edit to {path}", text, kind_for(path)
    elif tool.endswith("claude-artifacts__publish_files"):
        for f in data.get("files") or []:
            served, local = f.get("as", ""), f.get("path")
            if local and served.lower().endswith(PROSE_SUFFIXES):
                p = Path(local)
                if p.is_file():
                    yield served, p.read_text(encoding="utf-8"), kind_for(served)
    elif tool == "Bash":
        command = data.get("command", "")
        if not CLIENT_PAGE.search(command):
            return
        cwd = Path(event.get("cwd") or ".")
        words = shlex.split(command.split("&&")[-1] if "&&" in command else command)
        for i, w in enumerate(words):
            if w.endswith("client-page.sh") and i + 2 < len(words) and words[i + 1] in ("publish", "d1-publish"):
                page = Path(words[i + 2]).expanduser()
                page = page if page.is_absolute() else cwd / page
                if page.is_file() and page.suffix.lower() in PROSE_SUFFIXES:
                    yield str(page), page.read_text(encoding="utf-8"), kind_for(page.name)


def main():
    try:
        event = json.load(sys.stdin)
        blocked = []
        for label, raw, kind in targets(event):
            hard = [f for f in check_writing.check_text(raw, kind) if f[1] == "HARD"]
            if hard:
                blocked.append((label, hard))
    except Exception:  # fail open: a broken hook must never stop work
        return 0
    if not blocked:
        return 0
    lines = ["writing-standard: the page breaks hard writing rules, so it was not published."]
    for label, hard in blocked:
        lines.append(f"{label}: {len(hard)} HARD")
        for number, _level, rule, match, context in hard[:20]:
            lines.append(f"  L{number}  {rule}: \"{match}\"  -- {context}")
        if len(hard) > 20:
            lines.append(f"  ... and {len(hard) - 20} more")
    lines.append("Rewrite each one without changing the meaning (see the writing-standard skill). "
                 "For a literal use, add <!-- writing-ok: word --> to the page or data-writing-ok on "
                 "the element, then publish again.")
    print("\n".join(lines), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
