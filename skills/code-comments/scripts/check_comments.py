#!/usr/bin/env python3
"""Flag code comments that break the code-comments skill's rules.

Only the lines a change adds are checked, so comments that were already in the file are never
reported. Standard library only.

Usage:
  check_comments.py                       uncommitted changes (staged, unstaged, untracked) vs HEAD
  check_comments.py --base origin/dev     everything the branch adds since it left origin/dev,
                                          uncommitted changes included
  check_comments.py --files a.ts b.py     every comment in these files
  git diff | check_comments.py --stdin    a unified diff on stdin

Options:
  --repo PATH     run the git commands in this repository (default: the current folder)
  --json          print findings as JSON
  --strict        LOOK findings also fail
  --ignore C5,C7  skip these rules

Rules (ids are stable; SKILL.md explains each):
  C1  change narration: the comment describes an edit, not the code
  C2  dates and relative time
  C3  ticket, PR or work item numbers
  C4  agent or tool authorship
  C5  commented-out code
  C6  dividers, banners and closing-brace labels
  C7  the comment restates the code next to it
  C8  TODO, FIXME, HACK or XXX added

Levels: HARD must be fixed (exit 1); LOOK needs a second look (exit 0 unless --strict).
Exit 2 on a usage or git error. The script reads patterns, not meaning: SKILL.md's checklist still
needs a read by eye.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SLASH = {
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".dart", ".java", ".kt", ".kts", ".swift",
    ".go", ".c", ".h", ".cc", ".cpp", ".hpp", ".cs", ".rs", ".php", ".scss", ".less", ".groovy",
    ".gradle", ".m", ".mm", ".proto", ".jsonc",
}
HASH = {
    ".py", ".rb", ".sh", ".bash", ".zsh", ".yml", ".yaml", ".toml", ".r", ".pl", ".tf", ".ps1",
    ".conf", ".ini", ".cfg", ".properties",
}
HASH_NAMES = {"Dockerfile", "Makefile", "Gemfile", "Podfile", "Procfile", ".gitignore", ".dockerignore"}
SLASH_NAMES = {"Jenkinsfile"}
CSS = {".css"}
MARKUP = {".html", ".htm", ".xml", ".svg"}
MIXED = {".vue", ".svelte", ".astro"}
SQL = {".sql"}

SKIP_PARTS = {"node_modules", "dist", "build", ".dart_tool", "vendor", "Pods", ".next", "coverage"}
SKIP_SUFFIXES = (".min.js", ".g.dart", ".freezed.dart", ".gr.dart", ".pb.go", ".lock")
SKIP_PREFIXES = ("app_localizations",)
SKIP_DIRS = ("lib/gen/",)

DIRECTIVE = re.compile(
    r"^\s*(eslint|@ts-|tslint|prettier-ignore|istanbul|c8 |noqa|type:\s*ignore|pylint|mypy|"
    r"ignore:|ignore_for_file|coverage:|nosec|nolint|go:|\+build|#region|#endregion|region\b|"
    r"endregion\b|@flow|@jsx|@vitest|@jest-environment|<reference|-\*-|frozen_string_literal|"
    r"rubocop|shellcheck|pragma|swiftlint|@generated|@license|@preserve|webpackChunkName|"
    r"language=|SPDX-License-Identifier|vim:|fmt:|isort:|black:|nocov)",
    re.I,
)


def family(path):
    p = Path(path)
    if p.name in HASH_NAMES or p.name.startswith("Dockerfile"):
        return "hash"
    if p.name in SLASH_NAMES:
        return "slash"
    ext = p.suffix.lower()
    for fam, exts in (("slash", SLASH), ("hash", HASH), ("css", CSS), ("markup", MARKUP),
                      ("mixed", MIXED), ("sql", SQL)):
        if ext in exts:
            return fam
    return None


def skipped(path):
    parts = set(Path(path).parts)
    name = Path(path).name
    return (bool(parts & SKIP_PARTS) or path.endswith(SKIP_SUFFIXES)
            or name.startswith(SKIP_PREFIXES)
            or any(path.startswith(d) or f"/{d}" in path for d in SKIP_DIRS))


# ----------------------------------------------------------------------------- comment extraction

def find_unquoted(line, marker, need_space_before=False, not_after=""):
    """Index of marker outside string literals, or -1."""
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "'\"`":
            quote = ch
        elif line.startswith(marker, i):
            before = line[i - 1] if i else ""
            if not_after and before and before in not_after:
                i += 1
                continue
            if need_space_before and before and not before.isspace():
                i += 1
                continue
            return i
        i += 1
    return -1


class Extractor:
    """Pulls comment text out of source lines, one file at a time, tracking block comments."""

    def __init__(self, fam):
        self.fam = fam
        self.block_end = None
        self._doc = False

    def reset(self):
        self.block_end = None

    def _close_block(self, line, kind):
        end = line.find(self.block_end)
        if end == -1:
            return [(line, kind, "")]
        self.block_end = None
        return [(line[:end], kind, "")]

    def extract(self, line):
        """Return a list of (comment_text, kind, code_before). kind: line, trailing, block, doc."""
        if self.block_end:
            text = line.strip()
            if not text.startswith(self.block_end):
                text = re.sub(r"^\*+\s?", "", text)
            return self._close_block(text, "doc" if self._doc else "block")
        stripped = line.lstrip()
        fam = self.fam
        if fam in ("slash", "css", "mixed"):
            res = self._c_style(line, stripped, allow_line=(fam != "css"))
            if res is not None:
                return res
        if fam in ("markup", "mixed"):
            idx = line.find("<!--")
            if idx != -1:
                rest = line[idx + 4:]
                end = rest.find("-->")
                kind = "line" if not line[:idx].strip() else "trailing"
                if end == -1:
                    self.block_end, self._doc = "-->", False
                    return [(rest, "block", line[:idx])]
                return [(rest[:end], kind, line[:idx])]
        if fam == "hash":
            if stripped.startswith("#!"):
                return []
            idx = find_unquoted(line, "#", need_space_before=True)
            if idx != -1:
                text = line[idx:].lstrip("#")
                kind = "line" if not line[:idx].strip() else "trailing"
                return [(text, kind, line[:idx])]
        if fam == "sql":
            idx = find_unquoted(line, "--")
            if idx != -1:
                kind = "line" if not line[:idx].strip() else "trailing"
                return [(line[idx + 2:], kind, line[:idx])]
        return []

    def _c_style(self, line, stripped, allow_line=True):
        if stripped.startswith("/*"):
            doc = stripped.startswith("/**") or stripped.startswith("/*!")
            body = stripped.lstrip("/").lstrip("*!")
            self.block_end, self._doc = "*/", doc
            return self._close_block(body, "doc" if doc else "block")
        if allow_line and stripped.startswith("//"):
            doc = stripped.startswith("///")
            return [(stripped.lstrip("/").lstrip("!"), "doc" if doc else "line", "")]
        if allow_line:
            idx = find_unquoted(line, "//", not_after=":")
            if idx > 0 and line[:idx].strip():
                return [(line[idx + 2:], "trailing", line[:idx])]
        idx = find_unquoted(line, "/*")
        if idx > 0 and line[:idx].strip():
            rest = line[idx + 2:]
            end = rest.find("*/")
            if end == -1:
                self.block_end, self._doc = "*/", False
                return [(rest, "trailing", line[:idx])]
            return [(rest[:end], "trailing", line[:idx])]
        return None


# ----------------------------------------------------------------------------- rules

def rx(pattern, flags=re.I):
    return re.compile(pattern, flags)


URL = rx(r"\b(?:https?://|www\.)\S+")
MONTHS = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
ABBR = r"(?:jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)"

NARRATION_HARD = [
    rx(r"\b(?:added|introduced|implemented|created)\s+(?:this\s+|it\s+)?(?:for|to support|to handle|because of|as part of|per|in response to)\b"),
    rx(r"\b(?:changed|switched|migrated|moved|renamed|converted)\s+(?:it\s+|this\s+)?(?:from|to|back)\s+\w"),
    rx(r"\bupdated\s+(?:to|for|so)\s+\w"),
    rx(r"\b(?:previously|formerly|was changed|were changed)\b"),
    rx(r"(?<!\bis )(?<!\bare )(?<!\bbe )(?<!\bwas )(?<!\bwere )(?<!\bbeen )(?<!\bbeing )(?<!\bgets )\bused to\b"),
    rx(r"\b(?:has|have) been (?:changed|updated|added|removed|replaced|fixed|moved|renamed|refactored)\b"),
    rx(r"\b(?:fix(?:ed)? for|bug ?fix|hot ?fix|quick fix|temp(?:orary)? fix|workaround for the bug)\b"),
    rx(r"\b(?:as (?:requested|discussed|agreed)|per (?:the )?(?:review|feedback|request|discussion|call|meeting|client))\b"),
    rx(r"^\s*(?:new|added|changed|updated|removed|fix(?:ed)?|modified|refactor(?:ed)?)\s*[:\-]"),
    rx(r"\b(?:old|new|previous) (?:logic|code|behaviou?r|implementation|version|way|flow|approach|method|function)\b"),
    rx(r"\binstead of the old\b"),
]
NARRATION_LOOK = rx(r"\b(?:now|no longer|originally|for now|temporary|temporarily|for the time being|at the moment|currently|recently|legacy)\b")

DATES = [
    rx(r"\b20\d\d-\d\d-\d\d\b"),
    rx(r"\b\d{1,2}/\d{1,2}/20\d\d\b"),
    rx(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTHS}|{ABBR})\b"),
    rx(rf"\b(?:{MONTHS}|{ABBR})\s+\d{{1,2}}(?:st|nd|rd|th)?\b"),
    rx(rf"\b(?:{MONTHS}|{ABBR})\s+20\d\d\b"),
    rx(r"\bq[1-4]\s+20\d\d\b"),
    rx(r"\b(?:today|yesterday|tomorrow|this (?:week|sprint|release)|last (?:week|sprint|release)|next (?:sprint|release))\b"),
]

TICKETS = [
    rx(r"\b(?:ticket|ado|story|task|bug|issue|work item|pr|pull request|jira|card)\s*#?\s*\d{2,}\b"),
    rx(r"(?<![\w&])#\d{3,}\b"),
    rx(r"\bab#\d+\b"),
]
JIRA = rx(r"\b([A-Z][A-Z0-9]{1,9})-\d+\b", 0)
JIRA_OK = {"UTF", "SHA", "ISO", "AES", "RFC", "HTTP", "TLS", "ES", "ECMA", "IEEE", "PEP", "CVE",
           "GHSA", "RSA", "MD", "HS", "RS", "ES", "PS", "X", "CRC", "BASE", "IPV", "HTML", "CSS"}

AGENTS = rx(r"\b(?:claude|copilot|chatgpt|gpt-?\d|codex|cursor ai|ai[- ]generated|generated (?:by|with) (?:ai|an? (?:llm|model|agent))|written by (?:ai|an agent))\b")

CODE_START = rx(
    r"^\s*(?:const|let|var|import|export|return|await|async|function|class|def|elif|else\b|try\b|"
    r"except|catch|finally|final|late|public|private|protected|static|void|if\s*\(|for\s*\(|"
    r"while\s*\(|switch\s*\(|console\.|print\(|debugPrint\(|logger\.|log\.|setState\(|this\.|self\.)"
)
CODE_END = rx(r"[)\]'\"`\d]\s*;\s*$|=[^=].*;\s*$|[()=>]\s*\{\s*$|^\s*[})\]]+[;,)]*\s*$")

DIVIDER = rx(r"([=\-*#~_+/])\1{3,}")
CLOSER = rx(r"^\s*(?:end(?: of)?|closes?)\s+(?:if|for|while|switch|function|fn|method|class|loop|block|component|try|section|\w+\(\))\s*$")

TODO = rx(r"\b(?:todo|fixme|hack|xxx)\b")

STOP = {
    "the", "a", "an", "to", "of", "for", "and", "or", "in", "on", "with", "by", "from", "this",
    "that", "it", "its", "is", "are", "be", "if", "then", "we", "our", "here", "into", "as", "at",
    "all", "new", "value", "variable", "function", "method", "call", "calls", "returns", "return",
}


def words_of_code(code):
    out = set()
    for ident in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", code):
        for part in re.split(r"_|(?<=[a-z0-9])(?=[A-Z])", ident):
            if part:
                out.add(part.lower())
    return out


def stem(w):
    for suffix in ("ies", "es", "s", "ing", "ed"):
        if len(w) > len(suffix) + 2 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def restates(text, code):
    words = [w.lower() for w in re.findall(r"[A-Za-z]+", text)]
    keep = [w for w in words if w not in STOP]
    if not keep or len(keep) > 6 or len(words) > 9:
        return False
    if re.search(r"\b(because|so that|otherwise|must|never|why|unless|until|else)\b", text, re.I):
        return False
    code_words = {stem(w) for w in words_of_code(code)} | words_of_code(code)
    return all(w in code_words or stem(w) in code_words for w in keep)


def check_comment(text, kind, code_context):
    """Return a list of (rule, level, what) for one comment's text."""
    found = []
    clean = text.strip()
    for suffix in ("*/", "-->"):
        if clean.endswith(suffix):
            clean = clean[: -len(suffix)].strip()
    if not clean or DIRECTIVE.match(clean):
        return found
    no_url = URL.sub(" ", clean)
    no_url = re.sub(r"`[^`]*`|\b[\w.]+\.now\(\)", " ", no_url)

    for p in NARRATION_HARD:
        m = p.search(no_url)
        if m:
            found.append(("C1", "HARD", f"change narration '{m.group(0).strip()}'"))
            break
    else:
        m = NARRATION_LOOK.search(no_url)
        if m:
            found.append(("C1", "LOOK", f"time word '{m.group(0)}': describe the code as it is"))

    for p in DATES:
        m = p.search(no_url)
        if m:
            found.append(("C2", "HARD", f"date or relative time '{m.group(0)}'"))
            break

    for p in TICKETS:
        m = p.search(no_url)
        if m:
            found.append(("C3", "HARD", f"ticket or PR number '{m.group(0)}'"))
            break
    else:
        for m in JIRA.finditer(no_url):
            if m.group(1) not in JIRA_OK:
                found.append(("C3", "HARD", f"ticket key '{m.group(0)}'"))
                break

    m = AGENTS.search(no_url)
    if m:
        found.append(("C4", "HARD", f"authorship '{m.group(0)}'"))

    if kind in ("line", "block") and (CODE_END.search(clean) or (
            CODE_START.search(clean) and re.search(r"[(={:]", clean))):
        found.append(("C5", "HARD", "looks like commented-out code"))

    if DIVIDER.search(clean):
        found.append(("C6", "HARD", "divider or banner"))
    elif CLOSER.search(clean):
        found.append(("C6", "HARD", "closing-brace label"))

    if kind in ("line", "trailing") and code_context and restates(clean, code_context):
        found.append(("C7", "LOOK", "restates the code next to it"))

    m = TODO.search(no_url)
    if m:
        found.append(("C8", "LOOK", f"'{m.group(0)}' added: put follow-ups in the plan or report"))
    return found


# ----------------------------------------------------------------------------- inputs

def git(args, repo):
    res = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {res.stderr.strip()}")
    return res.stdout


def parse_diff(diff_text):
    """Yield (path, [(line_no, text, added)]) per file; context lines are kept for look-ahead."""
    files = []
    current = None
    new_line = 0
    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            path = raw[4:].strip()
            if path == "/dev/null":
                current = None
                continue
            path = path[2:] if path.startswith("b/") else path
            current = (path, [])
            files.append(current)
        elif raw.startswith("--- ") or raw.startswith("diff ") or raw.startswith("index "):
            continue
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            new_line = int(m.group(1)) if m else 0
            if current:
                current[1].append(None)
        elif current is None:
            continue
        elif raw.startswith("+"):
            current[1].append((new_line, raw[1:], True))
            new_line += 1
        elif raw.startswith(" "):
            current[1].append((new_line, raw[1:], False))
            new_line += 1
    return files


def whole_file(path, repo="."):
    try:
        text = (Path(repo) / path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return [(i, line, True) for i, line in enumerate(text.splitlines(), 1)]


def scan(path, rows, ignore):
    fam = family(path)
    if not fam or skipped(path):
        return []
    ex = Extractor(fam)
    findings = []
    for idx, row in enumerate(rows):
        if row is None:
            ex.reset()
            continue
        line_no, text, added = row
        for comment, kind, code_before in ex.extract(text):
            if not added:
                continue
            context = code_before
            if kind == "line":
                context = next_code(rows, idx, fam)
            for rule, level, what in check_comment(comment, kind, context):
                if rule in ignore:
                    continue
                findings.append({"path": path, "line": line_no, "rule": rule, "level": level,
                                 "what": what, "comment": comment.strip()[:120]})
    return findings


def next_code(rows, idx, fam):
    probe = Extractor(fam)
    for row in rows[idx + 1: idx + 4]:
        if row is None:
            return ""
        text = row[1]
        if not text.strip():
            continue
        comments = probe.extract(text)
        if comments and not comments[0][2].strip():
            continue
        return text
    return ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--base", help="compare against the merge base with this ref")
    src.add_argument("--files", nargs="+", help="check every comment in these files")
    src.add_argument("--stdin", action="store_true", help="read a unified diff from stdin")
    ap.add_argument("--repo", default=".", help="repository to run git in")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--ignore", default="", help="comma-separated rule ids to skip")
    args = ap.parse_args(argv)
    ignore = {r.strip().upper() for r in args.ignore.split(",") if r.strip()}

    inputs = []
    if args.files:
        for f in args.files:
            rows = whole_file(f)
            if rows is None:
                print(f"skipped {f}: cannot read it", file=sys.stderr)
                continue
            inputs.append((f, rows))
    elif args.stdin:
        inputs = parse_diff(sys.stdin.read())
    else:
        repo = args.repo
        base = "HEAD"
        if args.base:
            base = git(["merge-base", args.base, "HEAD"], repo).strip()
        inputs = parse_diff(git(["diff", base, "-U3", "--no-color", "--no-ext-diff"], repo))
        for f in git(["ls-files", "--others", "--exclude-standard"], repo).splitlines():
            rows = whole_file(f, repo)
            if rows is not None:
                inputs.append((f, rows))

    findings = []
    for path, rows in inputs:
        findings.extend(scan(path, rows, ignore))

    hard = [f for f in findings if f["level"] == "HARD"]
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        for f in findings:
            print(f"{f['path']}:{f['line']}  {f['level']:4}  {f['rule']} {f['what']}  -- {f['comment']}")
        print(f"{len(hard)} hard, {len(findings) - len(hard)} look", file=sys.stderr)
    if hard or (args.strict and findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
