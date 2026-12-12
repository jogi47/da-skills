#!/usr/bin/env python3
"""doc-tidy: keep a project's Markdown docs in order.

Scans the doc areas a project's `docs/doc-tidy/config.json` names, gives each doc its status and signals (missing or
invalid status, archive candidate, stale status, broken link or path, explainer older than the code it names, stray
root doc, duplicate, empty, missing from the index, drifted copy between repos), writes a triage skeleton, and applies
the triage rows a person approved: set status lines, move files to `archive/`, rewrite every inbound link, delete exact
duplicates and empty files.

Python 3 standard library only; `git` on PATH, `gh` only for `scan --gh`. It never runs a git write: moves are plain
file moves, so the person (or the agent on a task branch) commits them.

Commands:
  init                      write a starter config
  scan [scope ...]          scan; write <out_dir>/<date>-scan.json and a triage skeleton
       [--json] [--git] [--gh] [--no-triage]
  apply <triage.md>         carry out the rows marked `y` in the first column
  check [--strict]          status rules for live plans and audits; exit 1 when enforced and broken
  links <path>              every inbound reference to a file
  migrate [scope ...]       move body `Status:` lines with a word from the set into frontmatter; leaves held docs
          [--dry-run]       and lines that name a second state for a triage row
  status-list [--check]     write the unfinished plans by status into the config's `status_list` file
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CONFIG_REL = "docs/doc-tidy/config.json"

STATUSES = ("draft", "approved", "in-progress", "built", "merged-dev", "on-stag", "done", "parked", "superseded",
            "dropped", "open")
ARCHIVABLE = ("merged-dev", "on-stag", "done", "superseded", "dropped")
STALE_CHECK = {"draft", "approved", "in-progress", "built"}
NEVER_TOUCH = {"parked", "open"}
STATUS_KINDS = {"plan", "audit"}

# Free-text statuses written before the fixed set, mapped to the word they most likely mean.
LEGACY = [
    (r"(merged|landed)\b.*\bstag", "on-stag"),
    (r"(on[ -]stag|in stag|staging)", "on-stag"),
    (r"(merged|landed|pr merged)", "merged-dev"),
    (r"(done|complete|finished|applied|released|shipped|live)", "done"),
    (r"(parked|on hold|paused|deferred)", "parked"),
    (r"(not pursued|dropped|abandoned|cancel|rejected|won't do|wont do)", "dropped"),
    (r"(superseded|replaced)", "superseded"),
    (r"(built|implemented|coded)", "built"),
    (r"(in progress|in-progress|building|started|underway|ongoing)", "in-progress"),
    (r"(approved|agreed|accepted)", "approved"),
    (r"(proposal|proposed|draft|awaiting|waiting|planned|plan\b|not started|todo|to do)", "draft"),
    (r"(open|findings)", "open"),
]

STATUS_LINE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?\*{0,2}status\*{0,2}[ \t]*:\*{0,2}[ \t]*(.*?)[ \t]*$", re.I | re.M)
STATUS_SEARCH_LINES = 30
MD_LINK = re.compile(r"\]\(([^)\s#]+)(#[^)\s]*)?\)")
# A backticked path that starts with ./ or ../, such as `../implementation-plans/x-plan.md`.
REL_TICK = re.compile(r"`(\.\.?/[^`\s]+)`")
BACKTICK = re.compile(r"`([^`\n]+)`")
PR_REF = re.compile(r"(?:\b([A-Za-z][\w-]*)\s?)?#(\d{1,5})\b|\bPR\s?#?(\d{1,5})\b|/pull/(\d{1,5})\b")
SHA_REF = re.compile(r"`([0-9a-f]{7,40})`")
MD_NAME = re.compile(r"[\w.-]+\.md\b")
SKIP_DIRS = {".git", "node_modules", "build", ".dart_tool", "Pods", "tmp", "worktrees", ".next", "coverage", "dist",
             "__pycache__", ".cmx"}
EMPTY_CHARS = 30
COPY_SIMILARITY = 0.8  # same filename in two repos and at least this alike: one copy of a doc that drifted
DEFAULT_VAGUE_WORDS = ["sweep", "bugfix", "bugs", "fix", "fixes", "misc", "wip", "followup", "tweaks", "cleanup",
                       "round", "part", "batch"]
NAME_STOPWORDS = {"a", "an", "the", "of", "for", "in", "on", "from", "with", "by", "its", "their", "plan", "ticket",
                  "tickets"}
NAME_WORDS_MAX = 8


# ----------------------------------------------------------------------------------------------------- basics

def today() -> dt.date:
    forced = os.environ.get("DOC_TIDY_TODAY")
    return dt.date.fromisoformat(forced) if forced else dt.date.today()


def run(cmd: list[str], cwd: Path | None = None) -> str:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False).stdout
    except OSError:
        return ""


def git(root: Path, *args: str) -> str:
    return run(["git", "-c", "core.quotepath=off", "-C", str(root), *args])


def rel(cfg: dict, p: Path) -> str:
    try:
        return p.resolve().relative_to(cfg["root"]).as_posix()
    except ValueError:
        return str(p)


def load_config(start: Path) -> dict:
    here = start.resolve()
    for d in (here, *here.parents):
        f = d / CONFIG_REL
        if f.is_file():
            cfg = json.loads(f.read_text(encoding="utf-8"))
            cfg["root"] = d
            cfg.setdefault("areas", [])
            cfg.setdefault("repos", [])
            cfg.setdefault("index_files", [])
            cfg.setdefault("link_roots", ["docs"])
            cfg.setdefault("repo_link_roots", ["docs", "README.md"])
            cfg.setdefault("holds", [])
            cfg.setdefault("archive_after_days", 14)
            cfg.setdefault("stale_after_days", 30)
            cfg.setdefault("out_dir", "tmp/skills/doc-tidy")
            cfg.setdefault("name_prefix", "")
            cfg.setdefault("enforce_status", False)
            cfg.setdefault("vague_name_words", [])
            cfg.setdefault("archive_statuses", list(ARCHIVABLE))
            wrong = [w for w in cfg["archive_statuses"] if w not in STATUSES or w in NEVER_TOUCH | STALE_CHECK]
            if wrong:
                raise SystemExit(f"doc-tidy: archive_statuses in {f} has {', '.join(wrong)}; use words from "
                                 f"{', '.join(ARCHIVABLE)}")
            cfg.setdefault("status_list", "")
            return cfg
    raise SystemExit(f"doc-tidy: no {CONFIG_REL} in {here} or its parents; run `init` first")


def expand(cfg: dict, raw: str, base: Path | None = None) -> Path:
    p = Path(os.path.expanduser(raw))
    return p if p.is_absolute() else (base or cfg["root"]) / p


def walk_md(top: Path, skip_archive: bool) -> list[Path]:
    if top.is_file():
        return [top] if top.suffix == ".md" else []
    out = []
    for dirpath, dirnames, filenames in os.walk(top):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not (skip_archive and d == "archive")]
        out += [Path(dirpath) / f for f in filenames if f.endswith(".md")]
    return sorted(out)


def git_roots(cfg: dict) -> list[tuple[str, Path]]:
    """(prefix, git top) for each repo, then the workspace itself (prefix '')."""
    roots = [(r["path"], cfg["root"] / r["path"]) for r in cfg["repos"] if (cfg["root"] / r["path"]).is_dir()]
    return roots + [("", cfg["root"])]


def owner(cfg: dict, path: str) -> tuple[str, Path]:
    for prefix, top in git_roots(cfg):
        if prefix and (path == prefix or path.startswith(prefix + "/")):
            return prefix, top
    return "", cfg["root"]


def inside(prefix: str, path: str) -> str:
    return path[len(prefix) + 1:] if prefix else path


def git_dates(top: Path, paths: list[str], content_only: bool = False) -> dict[str, str]:
    """Last commit date (YYYY-MM-DD) of each path under one git top, from one `git log` call.

    With `content_only`, a commit that changed nothing in a file but its status (frontmatter status keys, a body
    `Status:` line, its `Approval note:` relabel, blank lines) does not count for that file, so setting a status
    does not restart the quiet days that archiving and staleness are measured by. Renames are followed, so moving
    a doc to another folder does not restart them either."""
    if not paths or not ((top / ".git").exists()):
        return {}
    if not content_only:
        out = git(top, "log", "--format=@%cs", "--name-only", "--no-renames", "--", *paths)
        dates: dict[str, str] = {}
        cur = None
        for ln in out.splitlines():
            if ln.startswith("@"):
                cur = ln[1:]
            elif ln.strip() and cur:
                dates.setdefault(ln.strip(), cur)
        return dates
    # --follow takes one file only; a folder's own renames are found by -M when both ends sit inside it.
    follow = ["--follow"] if len(paths) == 1 and (top / paths[0]).is_file() else []
    out = git(top, "log", "--format=@%cs", "-p", "-U0", "-M", *follow, "--no-color", "--", *paths)
    content: dict[str, str] = {}
    anyc: dict[str, str] = {}
    current: dict[str, str] = {}  # a path in an older commit -> the doc's current path
    cur = path = None
    in_hunk = False
    for ln in out.splitlines():
        if ln.startswith("@") and not ln.startswith("@@"):
            cur, path, in_hunk = ln[1:], None, False
        elif ln.startswith("diff --git "):
            old, new = ln[len("diff --git a/"):].rsplit(" b/", 1)
            path, in_hunk = current.get(new, new), False
            current[old] = path
            if cur:
                anyc.setdefault(path, cur)
        elif ln.startswith("@@"):
            in_hunk = True
        elif in_hunk and path and cur and ln[:1] in "+-" and path not in content:
            if not status_only_line(ln[1:]):
                content[path] = cur
    return {p: content.get(p, d) for p, d in anyc.items()}


FM_STATUS_KEY = re.compile(r"^(?:status|updated|evidence|reviewed)[ \t]*:", re.I)
APPROVAL_LINE = re.compile(r"^[ \t]*\*{0,2}approval note\*{0,2}[ \t]*:", re.I)


def status_only_line(text: str) -> bool:
    """A diff line that only sets or retires a status (or records a review), so it does not make the content newer."""
    s = text.strip()
    return (not s or s == "---" or bool(FM_STATUS_KEY.match(s)) or bool(STATUS_LINE.match(text))
            or bool(APPROVAL_LINE.match(text)))


# ----------------------------------------------------------------------------------------------------- status

# The status lives in YAML frontmatter at the top of the doc, like a skill's SKILL.md:
#   ---
#   status: merged-dev
#   updated: 2026-10-27
#   evidence: "backend #103, portal #210"
#   ---
# A `Status:` line in the body is the older form: still read, reported by `check`, converted by `migrate`.
FRONTMATTER = re.compile(r"\A---[ \t]*\n(.*?\n)?---[ \t]*(?:\n|\Z)", re.S)
FM_KEY = re.compile(r"^([A-Za-z_][\w-]*)[ \t]*:[ \t]?(.*)$")
DATE_FORMATS = ("%d %b %Y", "%d %B %Y", "%Y-%m-%d", "%b %d %Y", "%B %d %Y")


def frontmatter(text: str) -> tuple[list[tuple[str, str]], str]:
    """(key, raw value) pairs of the leading frontmatter block, in order, and the text after it."""
    m = FRONTMATTER.match(text)
    if not m:
        return [], text
    pairs = []
    for ln in (m.group(1) or "").splitlines():
        km = FM_KEY.match(ln)
        if km:
            pairs.append((km.group(1), km.group(2).strip()))
        elif pairs:  # a continuation line: keep it with the key above so nothing is lost on rewrite
            k, v = pairs[-1]
            pairs[-1] = (k, v + "\n" + ln)
    return pairs, text[m.end():]


def fm_unquote(raw: str) -> str:
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        return re.sub(r'\\(["\\])', r"\1", raw[1:-1])
    if len(raw) >= 2 and raw[0] == raw[-1] == "'":
        return raw[1:-1].replace("''", "'")
    return re.sub(r"[ \t]+#.*$", "", raw)  # an unquoted YAML value ends at a comment


def fm_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def iso_date(raw: str) -> str | None:
    raw = raw.strip().rstrip(".")
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def split_status_value(value: str) -> tuple[str, str | None, str]:
    """`word, date, evidence` (the triage and legacy form) -> (word, ISO date or None, evidence)."""
    parts = [p.strip() for p in value.split(",")]
    head = parts[0].split(None, 1)
    word = head[0].lower().strip("`*_.") if head else ""
    rest = ([head[1]] if len(head) > 1 else []) + parts[1:]
    date = iso_date(rest[0]) if rest else None
    if date:
        rest = rest[1:]
    return word, date, ", ".join(r for r in rest if r)


def body_status(text: str) -> re.Match | None:
    return STATUS_LINE.search("\n".join(frontmatter(text)[1].splitlines()[:STATUS_SEARCH_LINES]))


def status_place(text: str) -> str | None:
    """Where the doc's status lives: `frontmatter`, `body` (the older form), or None."""
    if any(k == "status" for k, _ in frontmatter(text)[0]):
        return "frontmatter"
    return "body" if body_status(text) else None


def parse_status(text: str) -> tuple[str | None, str | None]:
    fm = {k: fm_unquote(v) for k, v in frontmatter(text)[0]}
    if "status" in fm:
        word = fm["status"].strip().lower()
        value = ", ".join(x for x in (word, fm.get("updated", "").strip(), fm.get("evidence", "").strip()) if x)
        return value, word
    m = body_status(text)
    if not m:
        return None, None
    value = m.group(1).strip().strip("*").strip()
    word = re.split(r"[\s,;:(]", value.lower(), maxsplit=1)[0].strip("`*_.") if value else ""
    return value, word


def suggest_status(value: str) -> str | None:
    low = value.lower()
    for pattern, word in LEGACY:
        if re.search(pattern, low):
            return word
    return None


def status_value_with(word: str, value: str) -> str:
    return value if value.lower().startswith(word) else f"{word}, {value}"


# Words in the rest of a status line that name a state of their own ("Approved 2 Nov. Built the same day").
PROGRESS_WORDS = re.compile(r"\b(built|implemented|merged|landed|shipped|released|deployed|live|done|completed?|finished"
                            r"|on[ -]stag|staging|dropped|abandoned|not pursued|superseded|replaced|parked|on hold"
                            r"|paused)\b", re.I)


def mixed_status(value: str | None, word: str | None) -> str | None:
    """The first later word in a status line that names a different state than its first word, or None.

    "approved 2 Nov 2026. Built the same day" says built, not approved, so reading the first word would be wrong."""
    if not value or not word:
        return None
    parts = re.split(r"[\s,;:(]", value.strip(), maxsplit=1)
    rest = parts[1] if len(parts) > 1 else ""
    for m in PROGRESS_WORDS.finditer(rest):
        other = suggest_status(m.group(0))
        if other and other != word:
            return m.group(0).lower()
    return None


# ----------------------------------------------------------------------------------------------------- holds

def held_names(cfg: dict) -> set[str]:
    names = {h for h in cfg["holds"]}
    idx = cfg.get("memory_index")
    if not idx:
        return names
    index = expand(cfg, idx)
    try:
        text = index.read_text(encoding="utf-8")
    except OSError:
        return names
    section = cfg.get("hold_section", "Live holds")
    m = re.search(rf"(?im)^#+[ \t]*{re.escape(section)}[^\n]*\n(.*?)(?=^#+[ \t]|\Z)", text, re.S | re.M)
    if not m:
        return names
    for note in re.findall(r"\]\(([^)]+\.md)\)", m.group(1)):
        try:
            body = (index.parent / note).read_text(encoding="utf-8")
        except OSError:
            continue
        names |= set(MD_NAME.findall(body))
    return names


# ----------------------------------------------------------------------------------------------------- decisions

def decisions_path(cfg: dict) -> Path:
    return cfg["root"] / Path(CONFIG_REL).parent / "decisions.json"


def load_decisions(cfg: dict) -> dict:
    try:
        return json.loads(decisions_path(cfg).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def decision_key(action: str, value: str) -> str:
    """Flags differ by their Value (which signal); every other action is one per doc."""
    return f"flag:{value.strip()}" if action == "flag" else action


def content_date(cfg: dict, path: str) -> str:
    """The doc's last content change (status-only commits do not count), or its file date when untracked."""
    prefix, top = owner(cfg, path)
    top = top if prefix else cfg["root"]
    date = git_dates(top, [inside(prefix, path)], content_only=True).get(inside(prefix, path))
    return date or dt.date.fromtimestamp((cfg["root"] / path).stat().st_mtime).isoformat()


# ----------------------------------------------------------------------------------------------------- code references

def code_refs(cfg: dict, docs: list[str]) -> dict[str, list[str]]:
    """Files outside the link roots (code, tests, scripts, tool data, excluded folders) that name each doc by filename.

    `apply` rewrites links only in the link roots, so moving a doc these files name breaks them."""
    by_name: dict[str, list[str]] = {}
    for p in docs:
        by_name.setdefault(Path(p).name, []).append(p)
    if not by_name:
        return {}
    rewritten = {rel(cfg, f) for f in link_files(cfg)}
    own = (Path(CONFIG_REL).parent.as_posix() + "/", cfg["out_dir"].rstrip("/") + "/")  # doc-tidy's own files
    found: dict[str, set[str]] = {}
    for prefix, top in git_roots(cfg):
        if not (top / ".git").exists():
            continue
        args = ["grep", "-I", "-o", "-F"]
        for n in by_name:
            args += ["-e", n]
        for ln in git(top, *args).splitlines():
            f, _, name = ln.rpartition(":")
            if not f or name not in by_name:
                continue
            f_rel = f"{prefix}/{f}" if prefix else f
            if f_rel in rewritten or f_rel.startswith(own):
                continue
            for doc in by_name[name]:
                if f_rel != doc:
                    found.setdefault(doc, set()).add(f_rel)
    return {k: sorted(v) for k, v in found.items()}


# ----------------------------------------------------------------------------------------------------- scan

def area_list(cfg: dict) -> list[dict]:
    """Every area as {path, kind, prefix}, workspace first, plus the stray roots as kind 'stray'."""
    areas = [dict(a, prefix="") for a in cfg["areas"]]
    if cfg.get("stray_root"):
        areas.append({"path": cfg["stray_root"], "kind": "stray", "prefix": ""})
    for r in cfg["repos"]:
        for a in r.get("areas", []):
            areas.append({"path": f"{r['path']}/{a['path']}", "kind": a["kind"], "prefix": r["path"]})
        if r.get("stray_root"):
            areas.append({"path": f"{r['path']}/{r['stray_root']}", "kind": "stray", "prefix": r["path"]})
    return areas


def collect_docs(cfg: dict) -> list[dict]:
    docs, seen = [], set()
    for a in area_list(cfg):
        top = cfg["root"] / a["path"]
        if not top.is_dir():
            continue
        files = [p for p in top.glob("*.md") if p.name != "README.md"] if a["kind"] == "stray" else walk_md(top, True)
        for p in files:
            r = rel(cfg, p)
            if r in seen:
                continue
            seen.add(r)
            kind = "links-only" if a["kind"] in STATUS_KINDS and p.name.lower() in {"readme.md", "index.md"} else a["kind"]
            docs.append({"path": r, "kind": kind, "area": a["path"], "repo": a["prefix"]})
    return docs


def candidate_paths(text: str) -> list[str]:
    out = []
    for raw in BACKTICK.findall(text):
        s = raw.strip()
        if "/" not in s or any(c in s for c in " <>*{}$|\"'") or "://" in s or "..." in s \
                or s.startswith(("-", "~", "/", "@", "./", "..")):
            continue
        s = re.sub(r":[\d,\-]+$", "", s.split("#")[0]).rstrip("/")
        if s:
            out.append(s)
    return out


_SEARCH_CACHE: dict[tuple, list[Path]] = {}


def search_dirs(bases: tuple) -> list[Path]:
    """Each base and its folders two levels down: docs often write paths relative to `src/` or a tool's folder."""
    if bases not in _SEARCH_CACHE:
        out: list[Path] = []
        for b in bases:
            out.append(b)
            for d1 in sorted(x for x in b.iterdir() if x.is_dir() and x.name not in SKIP_DIRS and not x.name.startswith(".")) \
                    if b.is_dir() else []:
                out.append(d1)
                out += sorted(x for x in d1.iterdir() if x.is_dir() and x.name not in SKIP_DIRS and not x.name.startswith("."))
        _SEARCH_CACHE[bases] = out
    return _SEARCH_CACHE[bases]


def resolve_candidate(cfg: dict, bases: list[Path], s: str) -> tuple[Path | None, bool]:
    """(the file a backticked path names, looks like a path here). A path written relative to any base that has its
    first segment counts as found when it exists under one of them."""
    first = s.split("/", 1)[0]
    plausible = [b for b in search_dirs(tuple(bases)) if (b / first).exists()]
    for b in plausible:
        if (b / s).exists():
            return b / s, True
    return None, bool(plausible)


def ignored(top: Path, paths: list[str]) -> set[str]:
    """The paths git ignores under one top (a gitignored file missing locally is not a broken reference)."""
    if not paths or not (top / ".git").exists():
        return set()
    try:
        out = subprocess.run(["git", "-C", str(top), "check-ignore", "--no-index", "--stdin"], input="\n".join(paths),
                             capture_output=True, text=True, check=False).stdout
    except OSError:
        return set()
    return {ln.strip() for ln in out.splitlines() if ln.strip()}


def similar(a: str, b: str) -> float:
    import difflib
    m = difflib.SequenceMatcher(None, a.splitlines(), b.splitlines())  # by line: fast on long docs
    return m.ratio() if m.quick_ratio() >= COPY_SIMILARITY else 0.0


def scan(cfg: dict, scope: list[str], with_git: bool = False, with_gh: bool = False) -> dict:
    root = cfg["root"]
    docs = collect_docs(cfg)
    holds = held_names(cfg)
    index_text = "\n".join((root / f).read_text(encoding="utf-8") for f in cfg["index_files"] if (root / f).is_file())
    all_names = {Path(d["path"]).name for d in docs} | {p.name for a in area_list(cfg)
                                                        for p in walk_md(root / a["path"], False) if (root / a["path"]).is_dir()}

    # Last edit dates, one git call per git top.
    by_top: dict[str, list[dict]] = {}
    for d in docs:
        by_top.setdefault(owner(cfg, d["path"])[0], []).append(d)
    for prefix, group in by_top.items():
        top = owner(cfg, group[0]["path"])[1] if prefix else root
        dates = git_dates(top, sorted({inside(prefix, d["area"]) for d in group}), content_only=True)
        for d in group:
            d["last_edit"] = dates.get(inside(prefix, d["path"]))
            if not d["last_edit"]:
                d["last_edit"] = dt.date.fromtimestamp((root / d["path"]).stat().st_mtime).isoformat()
                d["untracked"] = True

    refs_to_date: dict[str, list[tuple[dict, str]]] = {}
    for d in docs:
        p = root / d["path"]
        text = p.read_text(encoding="utf-8", errors="replace")
        d["bytes"] = len(text.encode())
        d["hash"] = hashlib.sha1(text.encode()).hexdigest()
        d["text"] = text  # dropped before the report is returned
        d["age_days"] = (today() - dt.date.fromisoformat(d["last_edit"])).days
        d["held"] = Path(d["path"]).name in holds
        d["signals"] = []
        d["refs"] = sorted({m.group(0).strip() for m in PR_REF.finditer(text)} | set(SHA_REF.findall(text)))[:12]
        value, word = parse_status(text)
        d["status"], d["status_word"] = value, word
        d["status_valid"] = word in STATUSES if word else False
        d["suggested_status"] = None
        d["reviewed"] = iso_date(fm_unquote(dict(frontmatter(text)[0]).get("reviewed", "")))
        sig = d["signals"].append

        body = "\n".join(ln for ln in frontmatter(text)[1].splitlines()
                         if not ln.lstrip().startswith("#") and not STATUS_LINE.match(ln))
        if len(re.sub(r"\s+", "", body)) < EMPTY_CHARS:
            sig({"type": "empty", "detail": f"{len(body.strip())} characters of body"})

        if d["kind"] in STATUS_KINDS:
            effective = word if d["status_valid"] else None
            if value is None:
                sig({"type": "missing-status", "detail": "no Status: line in the first lines"})
            elif not d["status_valid"]:
                d["suggested_status"] = suggest_status(value)
                effective = d["suggested_status"]
                sig({"type": "invalid-status", "detail": f"'{value[:80]}' -> {d['suggested_status'] or '?'}"})
            elif status_place(text) == "body" and mixed_status(value, word):
                sig({"type": "mixed-status", "detail": f"'{value[:80]}' starts {word} but also says "
                                                       f"'{mixed_status(value, word)}'"})
            if effective == "superseded":
                targets = [n for n in MD_NAME.findall(value or "") if n != Path(d["path"]).name]
                if not any(n in all_names for n in targets):
                    sig({"type": "superseded-target-missing", "detail": "superseded must name the replacing doc"})
            problem = name_problem(cfg, d["path"])
            if problem:
                stem = name_from_title(text, cfg["vague_name_words"])
                dest = f"{Path(d['path']).parent.as_posix()}/{stem}.md" if stem else None
                clash = bool(dest) and ((root / dest).exists() or (p.parent / "archive" / Path(dest).name).exists())
                sig({"type": "vague-name", "detail": problem, "dest": dest, "clash": clash})
            if (p.parent / "archive" / p.name).exists():
                sig({"type": "name-reused", "detail": f"archive/{p.name} has the same name"})
            if d["held"] or effective in NEVER_TOUCH:
                d["signals"] = [s for s in d["signals"] if s["type"] in {"invalid-status", "missing-status"}
                                and effective not in NEVER_TOUCH]
                continue
            if effective in cfg["archive_statuses"] and d["age_days"] >= cfg["archive_after_days"]:
                sig({"type": "archive-candidate", "detail": f"{effective}, {d['age_days']} days since last edit"})
            if effective in STALE_CHECK and d["age_days"] >= cfg["stale_after_days"]:
                sig({"type": "stale-status", "detail": f"{effective}, {d['age_days']} days since last edit"})

        if d["kind"] == "stray":
            kebab = re.sub(r"[^a-z0-9]+", "-", Path(d["path"]).stem.lower()).strip("-")
            dest = f"{d['area']}/readme-docs/{kebab}.md"
            sig({"type": "stray-root", "detail": f"move to {dest}", "dest": dest})

        if d["kind"] == "explainer" and Path(d["path"]).name not in index_text:
            sig({"type": "missing-from-index", "detail": "not named in " + ", ".join(cfg["index_files"])})

        # Links and paths. Plans and audits record history, so only living docs are held to today's tree.
        if d["kind"] in STATUS_KINDS:
            continue
        base_dir = p.parent
        bases = ([root / d["repo"]] if d["repo"] else []) + [root] + [t for pre, t in git_roots(cfg) if pre]
        for target, _ in MD_LINK.findall(text):
            if "://" in target or target.startswith("mailto:"):
                continue
            if not (base_dir / target).exists():
                sig({"type": "broken-link", "detail": target})
        missing = []
        for s in dict.fromkeys(candidate_paths(text)):
            if any(s.startswith(x) for x in cfg.get("ignore_path_prefixes", ["tmp/"])):
                continue
            dest, plausible = resolve_candidate(cfg, bases, s)
            if dest is None:
                if plausible:
                    missing.append(s)
            elif d["kind"] in {"explainer", "stray"} and dest.is_file() and dest.suffix != ".md":
                refs_to_date.setdefault(rel(cfg, dest), []).append((d, s))
        if missing:
            skip = set()
            for b in bases:
                skip |= ignored(b, missing)
            for s in missing:
                if s not in skip:
                    sig({"type": "broken-path", "detail": s})

    # Explainers older than the code they name.
    by_top_paths: dict[str, list[str]] = {}
    for path in refs_to_date:
        by_top_paths.setdefault(owner(cfg, path)[0], []).append(path)
    newer: dict[str, list[str]] = {}
    for prefix, paths in by_top_paths.items():
        top = owner(cfg, paths[0])[1]
        dates = git_dates(top, [inside(prefix, x) for x in paths])
        for path in paths:
            when = dates.get(inside(prefix, path))
            for d, shown in refs_to_date[path]:
                if when and when > max(d["last_edit"], d.get("reviewed") or ""):
                    newer.setdefault(d["path"], []).append(f"{shown} ({when})")
    for d in docs:
        if d["path"] in newer:
            items = newer[d["path"]]
            d["signals"].append({"type": "subject-changed",
                                 "detail": f"code changed since the doc ({d['last_edit']}): " + ", ".join(items[:5])
                                 + (f" and {len(items) - 5} more" if len(items) > 5 else "")})

    # Duplicates (keep the one the index names, else the oldest) and drifted copies across repos.
    by_hash: dict[str, list[dict]] = {}
    by_name: dict[str, list[dict]] = {}
    for d in docs:
        by_hash.setdefault(d["hash"], []).append(d)
        by_name.setdefault(Path(d["path"]).name, []).append(d)
    for group in by_hash.values():
        if len(group) < 2:
            continue
        keeper = sorted(group, key=lambda x: (Path(x["path"]).name not in index_text, x["last_edit"], x["path"]))[0]
        for d in group:
            if d is not keeper and owner(cfg, d["path"])[0] == owner(cfg, keeper["path"])[0]:
                d["signals"].append({"type": "duplicate", "detail": f"same text as {keeper['path']}", "of": keeper["path"]})
    for name, group in by_name.items():
        if name.lower() in {"readme.md", "index.md"}:
            continue
        for d in group:  # a near-copy in another repo that has drifted; same-named docs that differ by design are left
            others = [x["path"] for x in group if x is not d and owner(cfg, x["path"])[0] != owner(cfg, d["path"])[0]
                      and x["hash"] != d["hash"] and similar(x["text"], d["text"]) >= COPY_SIMILARITY]
            if others:
                d["signals"].append({"type": "copy-drift", "detail": "drifted copy of " + ", ".join(others)})
    for d in docs:
        d.pop("text", None)

    # An archive candidate that code, tests or tool files name would break them when it moves.
    candidates = [d["path"] for d in docs if any(s["type"] == "archive-candidate" for s in d["signals"])]
    for path, files in code_refs(cfg, candidates).items():
        d = next(x for x in docs if x["path"] == path)
        d["signals"].append({"type": "named-in-code", "detail": ", ".join(files[:6])
                             + (f" and {len(files) - 6} more" if len(files) > 6 else ""), "files": files})

    # Rows a person declined stay declined until the doc's content changes.
    decided = load_decisions(cfg)
    for d in docs:
        d["declined"] = sorted(k for k, v in decided.get(d["path"], {}).items() if v.get("last_edit") == d["last_edit"])

    if with_git or with_gh:
        for d in docs:
            if d["kind"] in STATUS_KINDS and any(s["type"] in {"missing-status", "invalid-status", "stale-status"}
                                                 for s in d["signals"]):
                d["evidence"] = evidence(cfg, d, with_gh)

    if scope:
        wanted = [s.rstrip("/") for s in scope]
        docs = [d for d in docs if any(d["path"] == w or d["path"].startswith(w + "/") for w in wanted)]
    counts: dict[str, int] = {}
    for d in docs:
        for s in d["signals"]:
            counts[s["type"]] = counts.get(s["type"], 0) + 1
    return {"date": today().isoformat(), "root": str(root), "scope": scope, "docs": docs, "counts": counts}


def name_problem(cfg: dict, path: str) -> str | None:
    vague = cfg["vague_name_words"]
    if not vague:
        return None
    words = Path(path).stem.lower().split("-")
    hit = next((w for w in words[:2] if w in vague), None)
    if hit:
        return f"starts with the vague word '{hit}'"
    if len(words) > 1 and len(words[-1]) == 1:
        return f"ends in a bare '-{words[-1]}'"
    return None


def name_from_title(text: str, vague: list[str]) -> str | None:
    m = re.search(r"^#\s+(.+)$", frontmatter(text)[1], re.M)
    if not m:
        return None
    words = [w for w in re.findall(r"[a-z0-9]+", m.group(1).lower()) if w not in NAME_STOPWORDS]
    while words and words[0] in vague:
        words.pop(0)
    return "-".join(words[:NAME_WORDS_MAX]) or None


def topic_of(cfg: dict, path: str) -> str:
    stem = Path(path).stem
    if cfg["name_prefix"] and stem.startswith(cfg["name_prefix"]):
        stem = stem[len(cfg["name_prefix"]):]
    return re.sub(r"-(plan|overview|audit|report|notes?)$", "", stem)


def evidence(cfg: dict, d: dict, with_gh: bool) -> dict:
    topic = topic_of(cfg, d["path"])
    words = [w for w in topic.split("-") if len(w) > 2][:4]
    found: dict = {"topic": topic, "commits": [], "branches": [], "prs": []}
    if not words:
        return found
    rx = ".{0,3}".join(re.escape(w) for w in words)
    for prefix, top in git_roots(cfg):
        name = prefix or "workspace"
        for ln in git(top, "log", "--all", "-i", "-E", f"--grep={rx}", "--format=%cs %h %s", "-n", "3").splitlines():
            found["commits"].append(f"{name}: {ln[:120]}")
        for ln in git(top, "branch", "-a", "--format=%(refname:short)", "--list", f"*{'*'.join(words)}*").splitlines():
            found["branches"].append(f"{name}: {ln.strip()}")
        if with_gh and prefix:
            remote = git(top, "remote", "get-url", "origin").strip()
            m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", remote)
            if m:
                out = run(["gh", "pr", "list", "--repo", m.group(1), "--state", "all", "--limit", "5", "--search",
                           " ".join(words), "--json", "number,title,state,mergedAt,baseRefName"])
                try:
                    for pr in json.loads(out or "[]"):
                        found["prs"].append(f"{name} #{pr['number']} {pr['state']} -> {pr['baseRefName']} "
                                            f"{(pr.get('mergedAt') or '')[:10]} {pr['title'][:80]}")
                except json.JSONDecodeError:
                    pass
    return found


# ----------------------------------------------------------------------------------------------------- triage

def cell(s: str) -> str:
    return str(s).replace("|", "/").replace("\n", " ").strip()


def proposals(d: dict) -> list[tuple[str, str, str, str]]:
    """(action, value, evidence, confidence) rows the skeleton proposes for one doc."""
    rows = []
    types = {s["type"]: s for s in d["signals"]}
    ev_bits = [f"last edit {d['last_edit']} ({d['age_days']}d)"]
    if d.get("refs"):
        ev_bits.append("refs " + " ".join(d["refs"][:4]))
    ev = "; ".join(ev_bits)
    if "invalid-status" in types and d["suggested_status"]:
        rows.append(("status", status_value_with(d["suggested_status"], d["status"]), ev, "medium"))
    if "missing-status" in types or ("invalid-status" in types and not d["suggested_status"]):
        e = d.get("evidence") or {}
        extra = "; ".join((e.get("prs") or [])[:2] + (e.get("commits") or [])[:2])
        rows.append(("flag", "status needed", ev + (f"; {extra}" if extra else ""), "low"))
    if "mixed-status" in types:
        rows.append(("flag", "status names more than one state, judge it", types["mixed-status"]["detail"] + "; " + ev,
                     "low"))
    if "archive-candidate" in types and "named-in-code" in types:
        rows.append(("flag", "named in code, fix the reference or keep",
                     types["archive-candidate"]["detail"] + "; named by " + types["named-in-code"]["detail"], "-"))
    elif "archive-candidate" in types:
        rows.append(("archive", "", types["archive-candidate"]["detail"], "high" if d["status_valid"] else "medium"))
    if "stale-status" in types:
        rows.append(("flag", "status looks stale, confirm", types["stale-status"]["detail"] + "; " + ev, "low"))
    if "superseded-target-missing" in types:
        rows.append(("flag", "name the replacing doc", d["status"] or "", "low"))
    if "vague-name" in types:
        s = types["vague-name"]
        if s["dest"]:
            note = (f"name {s['detail']}; built from the title, so check it leads with the area; links outside "
                    "the repository (tickets, chat, pull requests) keep the old name")
            if s["clash"]:
                note += "; that name is taken, pick another"
            rows.append(("move", s["dest"], note, "low" if s["clash"] else "medium"))
        else:
            rows.append(("flag", "rename after what the plan changes", f"name {s['detail']}, no title to build from",
                         "-"))
    if "name-reused" in types:
        rows.append(("flag", "rename: an archived doc has this name", types["name-reused"]["detail"], "-"))
    if "stray-root" in types:
        rows.append(("move", types["stray-root"]["dest"], "stray doc at the docs root", "high"))
    if "duplicate" in types:
        rows.append(("delete", types["duplicate"]["of"], types["duplicate"]["detail"], "high"))
    elif "empty" in types:
        rows.append(("delete", "", types["empty"]["detail"], "medium"))
    for t in ("broken-link", "broken-path"):
        items = [s["detail"] for s in d["signals"] if s["type"] == t]
        if items:
            rows.append(("flag", f"fix {t}", ", ".join(items[:6]), "-"))
    for t in ("missing-from-index", "subject-changed", "copy-drift"):
        if t in types:
            rows.append(("flag", t, types[t]["detail"], "-"))
    declined = set(d.get("declined") or [])
    return [r for r in rows if decision_key(r[0], r[1]) not in declined]


def triage_markdown(report: dict, label: str) -> str:
    lines = [f"# Doc tidy triage, {report['date']}, {label}", "",
             "Put `y` in the first column of each row to approve it, or `n` to decline it: a declined row is recorded",
             "and not proposed again until the doc's content changes. Rows left blank are skipped and counted as",
             "undecided. Edit Action or Value freely. Actions: `status` (Value is the new status text), `archive`,",
             "`move` (Value is the destination), `delete` (Value names the identical file it duplicates, or empty for an",
             "empty file), `reviewed` (an explainer checked against the code; Value is the date, default today), `edit`",
             "(made by hand), `flag` and `keep` (no change).", "",
             "| ok | # | File | Action | Value | Evidence | Confidence |", "|---|---|---|---|---|---|---|"]
    n = 0
    for d in report["docs"]:
        for action, value, ev, conf in proposals(d):
            n += 1
            lines.append(f"|  | {n} | {d['path']} | {action} | {cell(value)} | {cell(ev)} | {conf} |")
    if not n:
        lines.append("|  |  | nothing to do |  |  |  |  |")
    return "\n".join(lines) + "\n"


APPROVE = {"y", "yes", "x"}
DECLINE = {"n", "no"}


def parse_triage(text: str) -> list[dict]:
    """Every numbered row, with its decision: `ok` is `y` (approved), `n` (declined) or '' (undecided)."""
    rows = []
    for ln in text.splitlines():
        if not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) < 5 or not cells[1].isdigit() or not cells[2]:
            continue
        mark = cells[0].lower()
        ok = "y" if mark in APPROVE else "n" if mark in DECLINE else ""
        rows.append({"ok": ok, "path": cells[2], "action": cells[3].lower(), "value": cells[4]})
    return rows


# ----------------------------------------------------------------------------------------------------- apply

# A line that starts a new block rather than continuing a wrapped paragraph: a heading, table row, list item,
# fence, rule, or a `**Field:**` / `Field:` label.
NEW_BLOCK = re.compile(r"^[ \t]*(?:#|\||[-*+][ \t]|\d+\.[ \t]|```|---|\*\*[^*\n]+:\*\*|[A-Z][\w ]{0,40}:[ \t])")
APPROVAL_LABEL = "Approval note"


def set_status(text: str, value: str) -> str:
    """Write `word, date, evidence` into the frontmatter (keeping its other keys) and retire the body Status line.

    A one-line body status is removed. One that wraps onto the next line usually holds the approval record, and
    removing only its first line would leave the rest dangling, so it is kept and relabelled `Approval note:`."""
    word, date, evidence = split_status_value(value)
    pairs, body = frontmatter(text)
    lines = body.splitlines(keepends=True)
    for i, ln in enumerate(lines[:STATUS_SEARCH_LINES]):
        if STATUS_LINE.match(ln.rstrip("\n")):
            if not date and not evidence:  # keep a legacy line's date and evidence when the new value has none
                _, date, evidence = split_status_value(STATUS_LINE.match(ln.rstrip("\n")).group(1).strip("* "))
            before, after = lines[:i], lines[i + 1:]
            if after and after[0].strip() and not NEW_BLOCK.match(after[0]):
                lines = before + [re.sub(r"(?i)status", APPROVAL_LABEL, ln, count=1)] + after
                break
            if before and not before[-1].strip() and after and not after[0].strip():
                after = after[1:]
            lines = before + after
            break
    new = {"status": word, "updated": date or today().isoformat()}
    if evidence:
        new["evidence"] = fm_quote(evidence)
    out, seen = [], set()
    for k, v in pairs:
        if k in new:
            out.append((k, new[k]))
            seen.add(k)
        elif k != "evidence":
            out.append((k, v))
    out += [(k, v) for k, v in new.items() if k not in seen]
    head = "".join(f"{k}: {v}\n" for k, v in out)
    return f"---\n{head}---\n" + "".join(lines)


def set_fm_key(text: str, key: str, value: str) -> str:
    """Set one frontmatter key, keeping the others in order; add the block when the doc has none."""
    pairs, body = frontmatter(text)
    if any(k == key for k, _ in pairs):
        pairs = [(k, value if k == key else v) for k, v in pairs]
    else:
        pairs.append((key, value))
    return "---\n" + "".join(f"{k}: {v}\n" for k, v in pairs) + "---\n" + body


def migrate(cfg: dict, scope: list[str] | None, dry_run: bool = False) -> dict:
    """Move every body `Status:` line whose word is in the set into frontmatter. Mechanical, so anything that needs
    judgment is left and listed: a held doc, a word outside the set, a line that names a second state.

    Returns {"changed": [paths], "skipped": {path: why}}; with `dry_run`, nothing is written."""
    changed: list[str] = []
    skipped: dict[str, str] = {}
    holds = held_names(cfg)
    wanted = [s.rstrip("/") for s in scope or []]
    for d in collect_docs(cfg):
        if wanted and not any(d["path"] == w or d["path"].startswith(w + "/") for w in wanted):
            continue
        if d["kind"] not in STATUS_KINDS:
            continue
        f = cfg["root"] / d["path"]
        if excluded(cfg, f):
            continue
        text = f.read_text(encoding="utf-8")
        if status_place(text) != "body":
            continue
        if Path(d["path"]).name in holds:
            skipped[d["path"]] = "held: never changed by migrate"
            continue
        value, word = parse_status(text)
        if word not in STATUSES:
            skipped[d["path"]] = f"'{word}' is not in the set: judge it in a triage row"
            continue
        other = mixed_status(value, word)
        if other:
            skipped[d["path"]] = f"starts {word} but also says '{other}': judge it in a triage row"
            continue
        _, date, evidence = split_status_value(value)
        if not date:  # an undated line keeps the date the doc last changed, never today's
            date = last_changed(cfg, d["path"])
            value = ", ".join(x for x in (word, date, evidence) if x)
        if not dry_run:
            f.write_text(set_status(text, value), encoding="utf-8")
        changed.append(d["path"])
    return {"changed": changed, "skipped": skipped}


def last_changed(cfg: dict, path: str) -> str:
    """The doc's last commit date in its own repo, or its file date when it is untracked."""
    prefix, top = owner(cfg, path)
    top = top if prefix else cfg["root"]
    date = git_dates(top, [inside(prefix, path)]).get(inside(prefix, path))
    return date or dt.date.fromtimestamp((cfg["root"] / path).stat().st_mtime).isoformat()


def safe_path(cfg: dict, raw: str) -> Path:
    p = (cfg["root"] / raw).resolve()
    p.relative_to(cfg["root"])  # raises ValueError outside the project
    return p


def excluded(cfg: dict, f: Path) -> bool:
    """A file under a `link_exclude` folder: owned by another tool, never edited here."""
    r = rel(cfg, f)
    return any(r == x.rstrip("/") or r.startswith(x.rstrip("/") + "/") for x in cfg.get("link_exclude", []))


def link_files(cfg: dict, include_excluded: bool = False) -> list[Path]:
    files: list[Path] = []
    for raw in cfg["link_roots"]:
        top = expand(cfg, raw)
        if top.exists():
            files += walk_md(top, False)
    for r in cfg["repos"]:
        for raw in cfg["repo_link_roots"]:
            top = cfg["root"] / r["path"] / raw
            if top.exists():
                files += walk_md(top, False)
    return sorted(f for f in set(files) if include_excluded or not excluded(cfg, f))


def path_forms(cfg: dict, p: Path) -> list[tuple[str, str]]:
    """(form, scope) strings a doc may be named by: absolute, project-relative, and repo-relative inside its repo."""
    r = rel(cfg, p)
    forms = [(str(p), "")]
    if str(p).startswith("/private/"):  # macOS: /var and /tmp resolve under /private, but text names them without it
        forms = [(str(p)[len("/private"):], ""), (str(p), "")]
    forms.append((r, ""))
    prefix, _ = owner(cfg, r)
    if prefix:
        forms.append((inside(prefix, r), prefix))
    return forms


def rewrite_links(cfg: dict, mapping: dict[Path, Path]) -> tuple[list[str], list[dict]]:
    changed, blocked = [], []
    reverse = {v: k for k, v in mapping.items()}
    files = set(link_files(cfg)) | set(mapping.values())
    for f in sorted(files):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        old_dir = (reverse.get(f) or f).parent
        new_dir = f.parent

        def fix_link(m: re.Match) -> str:
            target, anchor = m.group(1), m.group(2) or ""
            if "://" in target or target.startswith("mailto:"):
                return m.group(0)
            dest = Path(os.path.normpath(old_dir / target))
            if dest in mapping:
                return f"]({os.path.relpath(mapping[dest], new_dir)}{anchor})"
            if f in reverse:
                return f"]({os.path.relpath(dest, new_dir)}{anchor})"
            return m.group(0)

        def fix_tick(m: re.Match) -> str:
            target = m.group(1)
            dest = Path(os.path.normpath(old_dir / target))
            if dest in mapping:
                return f"`{os.path.relpath(mapping[dest], new_dir)}`"
            if f in reverse and dest.exists():
                return f"`{os.path.relpath(dest, new_dir)}`"
            return m.group(0)

        new = MD_LINK.sub(fix_link, text)
        new = REL_TICK.sub(fix_tick, new)
        f_rel = rel(cfg, f)
        f_prefix = owner(cfg, f_rel)[0] if not f_rel.startswith("/") else None
        for old, dest in mapping.items():
            for (o, scope), (n, _) in zip(path_forms(cfg, old), path_forms(cfg, dest)):
                # An in-repo path ("docs/x.md" inside app-repo) is rewritten inside that repo, and in project-level files
                # too unless the same path also exists at the project root, where it would be ambiguous.
                if scope and scope != f_prefix and (f_prefix or (cfg["root"] / o).exists()):
                    continue
                new = re.sub(rf"(?<![\w/.-]){re.escape(o)}(?![\w/-])", n.replace("\\", "\\\\"), new)
        if new != text:
            try:
                f.write_text(new, encoding="utf-8")
                changed.append(str(f))
            except OSError as e:
                blocked.append({"file": str(f), "error": str(e),
                                "replace": {str(k): str(v) for k, v in mapping.items()}})
    return changed, blocked


def is_empty_doc(text: str) -> bool:
    body = "\n".join(ln for ln in frontmatter(text)[1].splitlines()
                     if not ln.lstrip().startswith("#") and not STATUS_LINE.match(ln))
    return len(re.sub(r"\s+", "", body)) < EMPTY_CHARS


def record_declined(cfg: dict, rows: list[dict]) -> list[str]:
    """Remember declined rows with the doc's content date, so scan stops proposing them until the doc changes."""
    if not rows:
        return []
    decided = load_decisions(cfg)
    out = []
    for row in rows:
        try:
            src = safe_path(cfg, row["path"])
        except ValueError:
            continue
        if not src.is_file():
            continue
        decided.setdefault(row["path"], {})[decision_key(row["action"], row["value"])] = {
            "declined": today().isoformat(), "last_edit": content_date(cfg, row["path"])}
        out.append(f"{row['path']} {row['action']}")
    f = decisions_path(cfg)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(decided, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out


def apply(cfg: dict, triage: Path) -> dict:
    every = parse_triage(triage.read_text(encoding="utf-8"))
    rows = [r for r in every if r["ok"] == "y"]
    report = {"status": [], "reviewed": [], "moved": {}, "deleted": [], "refused": [], "links_changed": [],
              "blocked": [], "code_refs": [], "undecided": sum(1 for r in every if not r["ok"])}
    report["declined"] = record_declined(cfg, [r for r in every if r["ok"] == "n"])
    order = {"status": 0, "reviewed": 0, "archive": 1, "move": 1, "delete": 2}
    for row in sorted(rows, key=lambda r: order.get(r["action"], 9)):
        try:
            src = safe_path(cfg, row["path"])
        except ValueError:
            report["refused"].append({**row, "why": "outside the project"})
            continue
        act = row["action"]
        if act in {"flag", "keep", "edit", ""}:  # edit rows are made by hand from the row's facts
            continue
        if not src.is_file():
            report["refused"].append({**row, "why": "file not found"})
            continue
        if act == "status":
            if not row["value"] or parse_status(f"Status: {row['value']}")[1] not in STATUSES:
                report["refused"].append({**row, "why": "value must start with a word from the status set"})
                continue
            src.write_text(set_status(src.read_text(encoding="utf-8"), row["value"]), encoding="utf-8")
            report["status"].append(row["path"])
        elif act == "reviewed":
            when = iso_date(row["value"]) if row["value"] else today().isoformat()
            if not when:
                report["refused"].append({**row, "why": "Value must be a date or empty for today"})
                continue
            src.write_text(set_fm_key(src.read_text(encoding="utf-8"), "reviewed", when), encoding="utf-8")
            report["reviewed"].append(row["path"])
        elif act in {"archive", "move"}:
            if act == "archive":
                dest = src.parent / "archive" / src.name
            else:
                try:
                    dest = safe_path(cfg, row["value"])
                except ValueError:
                    report["refused"].append({**row, "why": "destination outside the project"})
                    continue
            if dest.exists():
                report["refused"].append({**row, "why": f"{rel(cfg, dest)} already exists"})
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.rename(src, dest)
            report["moved"][str(src)] = str(dest)
        elif act == "delete":
            text = src.read_text(encoding="utf-8")
            other = None
            if row["value"]:
                try:
                    other = safe_path(cfg, row["value"])
                except ValueError:
                    other = None
            same = other is not None and other.is_file() and other != src and other.read_text(encoding="utf-8") == text
            if not (same or is_empty_doc(text)):
                report["refused"].append({**row, "why": "only exact duplicates and empty files are deleted"})
                continue
            src.unlink()
            report["deleted"].append(row["path"])
        else:
            report["refused"].append({**row, "why": f"unknown action '{act}'"})
    report["excluded_refs"] = []
    if report["moved"]:
        mapping = {Path(k): Path(v) for k, v in report["moved"].items()}
        report["links_changed"], report["blocked"] = rewrite_links(cfg, mapping)
        for f in (x for x in link_files(cfg, include_excluded=True) if excluded(cfg, x)):
            text = f.read_text(encoding="utf-8", errors="replace")
            for old in mapping:
                if any(o in text for o, _ in path_forms(cfg, old)) or old.name in text:
                    report["excluded_refs"].append(f"{rel(cfg, f)} names {rel(cfg, old)} (moved; left unedited)")
        old_rel = {rel(cfg, Path(k)): rel(cfg, Path(v)) for k, v in report["moved"].items()}
        excluded_files = {x.split(" names ", 1)[0] for x in report["excluded_refs"]}
        for old, files in code_refs(cfg, list(old_rel)).items():
            for f in files:
                if f != old_rel[old] and f not in excluded_files:
                    report["code_refs"].append(f"{f} names {old} (moved to {old_rel[old]}; update it by hand)")
    return report


# ----------------------------------------------------------------------------------------------------- check, links

def check(cfg: dict) -> list[dict]:
    problems = []
    holds = held_names(cfg)
    names = {p.name for a in area_list(cfg) if (cfg["root"] / a["path"]).is_dir()
             for p in walk_md(cfg["root"] / a["path"], False)}
    for d in collect_docs(cfg):
        if d["kind"] not in STATUS_KINDS:
            continue
        held = Path(d["path"]).name in holds
        text = (cfg["root"] / d["path"]).read_text(encoding="utf-8", errors="replace")
        value, word = parse_status(text)
        if value is None:
            problems.append({"path": d["path"], "problem": "no status in frontmatter"})
        elif word not in STATUSES:
            problems.append({"path": d["path"], "problem": f"status '{word}' is not in the set"})
        elif word == "superseded" and not any(n in names for n in MD_NAME.findall(value) if n != Path(d["path"]).name):
            problems.append({"path": d["path"], "problem": "superseded names no replacing doc that exists"})
        elif status_place(text) == "body" and not held:  # a held doc keeps its form until the hold lifts
            problems.append({"path": d["path"], "problem": "status is a body Status: line; move it to frontmatter "
                                                           "(`doc_tidy.py migrate`)"})
    return problems


def inbound(cfg: dict, target: Path) -> list[str]:
    target = target.resolve()
    hits = []
    for f in link_files(cfg):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for n, ln in enumerate(text.splitlines(), 1):
            linked = any(Path(os.path.normpath(f.parent / t)) == target for t, _ in MD_LINK.findall(ln) if "://" not in t)
            named = any(re.search(rf"(?<![\w/.-]){re.escape(o)}(?![\w/-])", ln) for o, _ in path_forms(cfg, target))
            if linked or named:
                hits.append(f"{f}:{n}: {ln.strip()[:140]}")
    return hits


# ----------------------------------------------------------------------------------------------------- init

def init(root: Path) -> Path:
    f = root / CONFIG_REL
    if f.exists():
        raise SystemExit(f"doc-tidy: {f} exists; edit it instead")
    kinds = {"implementation-plans": "plan", "readme-docs": "explainer", "issues-info-docs": "audit"}

    def areas_in(base: Path) -> list[dict]:
        docs = base / "docs"
        return [{"path": f"docs/{d.name}", "kind": kinds.get(d.name, "links-only")}
                for d in sorted(docs.iterdir()) if d.is_dir()] if docs.is_dir() else []

    repos = [{"path": d.name, "base": "main", "stray_root": "docs", "areas": areas_in(d)}
             for d in sorted(root.iterdir()) if d.is_dir() and (d / ".git").exists()]
    cfg = {"areas": areas_in(root), "stray_root": "docs", "repos": repos,
           "index_files": [], "link_roots": ["docs"], "repo_link_roots": ["docs", "README.md"],
           "memory_index": "", "hold_section": "Live holds", "holds": [], "name_prefix": "",
           "archive_after_days": 14, "stale_after_days": 30, "out_dir": "tmp/skills/doc-tidy", "enforce_status": False,
           "vague_name_words": DEFAULT_VAGUE_WORDS}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return f


LIST_START = "<!-- doc-tidy:status-list:start -->"
LIST_END = "<!-- doc-tidy:status-list:end -->"
LIST_GROUPS = [("draft", "Draft"), ("approved", "Approved"), ("in-progress", "In progress"), ("parked", "Parked"),
               ("built", "Built, not yet merged"), (None, "No valid status")]


def status_section(cfg: dict, target: Path) -> str:
    """The marked section for `target`: live plans not yet merged, by status, then counts of the finished ones."""
    plans = []
    for d in collect_docs(cfg):
        if d["kind"] != "plan":
            continue
        p = cfg["root"] / d["path"]
        text = p.read_text(encoding="utf-8", errors="replace")
        value, word = parse_status(text)
        date = split_status_value(value)[1] if value else None
        title = re.search(r"^#[ \t]+(.+?)[ \t]*$", frontmatter(text)[1], re.M)
        plans.append({"link": Path(os.path.relpath(p, target.parent)).as_posix(),
                      "status": word if word in STATUSES else None, "date": date or "",
                      "title": title.group(1) if title else p.stem})
    plans.sort(key=lambda x: x["link"])
    plans.sort(key=lambda x: x["date"], reverse=True)
    lines = [LIST_START, "", "Written by the doc-tidy skill's `status-list` command from each plan's status. "
                             "Do not edit it by hand.", ""]
    for word, heading in LIST_GROUPS:
        group = [x for x in plans if x["status"] == word]
        if word is None and not group:
            continue
        lines += [f"### {heading} ({len(group)})", ""]
        lines += [f"- [{x['link']}]({x['link']}), {x['date'] or 'no date'}: {x['title']}" for x in group] or ["None."]
        lines.append("")
    listed = {w for w, _ in LIST_GROUPS}
    counts = [(w, sum(x["status"] == w for x in plans)) for w in STATUSES if w not in listed]
    finished = ", ".join(f"{n} `{w}`" for w, n in counts if n)
    lines += [f"Finished and not yet archived: {finished or 'none'}.", "", LIST_END]
    return "\n".join(lines)


def status_list(cfg: dict, check_only: bool) -> tuple[int, str]:
    """(exit code, message) after writing or checking the section in the config's `status_list` file."""
    if not cfg["status_list"]:
        return 1, "set status_list in the config to the file that holds the list"
    target = expand(cfg, cfg["status_list"])
    text = target.read_text(encoding="utf-8") if target.is_file() else ""
    start, end = text.find(LIST_START), text.find(LIST_END)
    if start == -1 or end < start:
        return 1, f"{rel(cfg, target)} needs the lines {LIST_START} and {LIST_END}"
    current, fresh = text[start:end + len(LIST_END)], status_section(cfg, target)
    if current == fresh:
        return 0, f"{rel(cfg, target)}: the status list is current"
    if check_only:
        return 1, f"{rel(cfg, target)}: the status list is out of date; run doc_tidy.py status-list"
    target.write_text(text[:start] + fresh + text[end + len(LIST_END):], encoding="utf-8")
    return 0, f"{rel(cfg, target)}: rewrote the status list"


# ----------------------------------------------------------------------------------------------------- CLI

def free_path(p: Path) -> Path:
    n = 2
    out = p
    while out.exists():
        out = p.with_name(f"{p.stem}-{n}{p.suffix}")
        n += 1
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="doc_tidy.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=["init", "scan", "apply", "check", "links", "migrate", "status-list"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--git", action="store_true", help="scan: gather commit and branch evidence for status rows")
    ap.add_argument("--gh", action="store_true", help="scan: also search pull requests with gh (implies --git)")
    ap.add_argument("--no-triage", action="store_true")
    ap.add_argument("--strict", action="store_true", help="check: fail even when the config does not enforce yet")
    ap.add_argument("--check", action="store_true", help="status-list: exit 1 when the list is out of date, write nothing")
    ap.add_argument("--dry-run", action="store_true", help="migrate: list what would change and what is left, write nothing")
    a = ap.parse_args(argv)

    if a.command == "init":
        print(f"wrote {init(Path(a.root).resolve())}")
        return 0
    cfg = load_config(Path(a.root))

    if a.command == "scan":
        report = scan(cfg, a.args, with_git=a.git or a.gh, with_gh=a.gh)
        out = cfg["root"] / cfg["out_dir"]
        out.mkdir(parents=True, exist_ok=True)
        label = "-".join(re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") for s in a.args)[:60] or "all"
        js = free_path(out / f"{report['date']}-{label}-scan.json")
        js.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if a.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return 0
        print(f"Scanned {len(report['docs'])} doc(s) in {', '.join(a.args) or 'every area'}; wrote {rel(cfg, js)}")
        for k, v in sorted(report["counts"].items(), key=lambda kv: -kv[1]):
            print(f"  {k}: {v}")
        if not a.no_triage:
            t = free_path(out / f"{report['date']}-{label}-triage.md")
            t.write_text(triage_markdown(report, ", ".join(a.args) or "all areas"), encoding="utf-8")
            print(f"Triage skeleton: {rel(cfg, t)}")
        return 0

    if a.command == "apply":
        if not a.args:
            ap.error("apply needs the triage file")
        report = apply(cfg, Path(a.args[0]).resolve())
        if a.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Status set: {len(report['status'])}; reviewed: {len(report['reviewed'])}; moved: {len(report['moved'])}; "
                  f"deleted: {len(report['deleted'])}; files with links rewritten: {len(report['links_changed'])}")
            print(f"Declined and recorded: {len(report['declined'])}; left undecided: {report['undecided']}"
                  + (" (mark each y or n so it stops coming back)" if report["undecided"] else ""))
            for src, dest in report["moved"].items():
                print(f"  moved {rel(cfg, Path(src))} -> {rel(cfg, Path(dest))}")
            for r in report["refused"]:
                print(f"  refused {r['path']} ({r['action']}): {r['why']}")
            for x in report["excluded_refs"]:
                print(f"  owned by another tool, fix there: {x}")
            for x in report["code_refs"]:
                print(f"  outside the link roots, fix by hand: {x}")
            for b in report["blocked"]:
                print(f"  could not write {b['file']} ({b['error']}): apply these replacements by hand: {b['replace']}")
            print("Undo: move files back (git mv dest src), then rerun `apply` with the reverse rows, or restore from git.")
        return 1 if report["blocked"] else 0

    if a.command == "migrate":
        out = migrate(cfg, a.args, dry_run=a.dry_run)
        verb = "would move" if a.dry_run else "status moved to frontmatter"
        for p in out["changed"]:
            print(f"  {verb}: {p}")
        for p, why in out["skipped"].items():
            print(f"  left: {p} ({why})")
        tail = "Dry run: nothing written." if a.dry_run else "Undo: restore from git."
        print(f"{len(out['changed'])} doc(s) {'to change' if a.dry_run else 'changed'}, {len(out['skipped'])} left. {tail}")
        return 0

    if a.command == "check":
        problems = check(cfg)
        for p in problems:
            print(f"{p['path']}: {p['problem']}")
        enforced = cfg["enforce_status"] or a.strict
        print(f"{len(problems)} status problem(s){'' if enforced else ' (warning only: enforce_status is false)'}")
        return 1 if problems and enforced else 0

    if a.command == "status-list":
        code, message = status_list(cfg, a.check)
        print(message, file=sys.stderr if code else sys.stdout)
        return code

    if a.command == "links":
        if not a.args:
            ap.error("links needs a path")
        for h in inbound(cfg, (Path(a.root) / a.args[0])):
            print(h)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
