#!/usr/bin/env python3
"""Keep a project manual tied to the code it describes.

A manual made by the project-manual skill carries a JSON block:

    <script type="application/json" id="manual-sources">
    {"generated": "2026-12-01",
     "repos": {
      "backend": {"path": "../../clubmatch-backend", "commit": "3cd9585b0"}
     },
     "ignore": ["docs/plans/"],
     "sections": {
      "payments": ["backend:src/payments/", "backend:src/**/stripe*.js"],
      "example": [],
      "open": "summary"
     }}
    </script>

Repos: `path` is relative to the manual's own folder; each nested repository (and the workspace
itself, when sections cite its docs) gets its own key.

Sources: `<repo>:<pattern>`. `*` and `?` stay inside one folder, `**` crosses folders, and a pattern
ending in `/` means everything under that folder (wildcards allowed: `src/*/models/`). Sources must be
files Git tracks, since only tracked files show up in a diff.

Special section values: `[]` is a snapshot (a worked example) that no code change makes stale;
`"summary"` is a section that sums up the rest (start here, open points, glossary, limits), which
`check` always lists for a re-read when anything changed.

`ignore` adds to the built-in list of files that never count as uncovered (tests, lock files,
translation catalogues, native build folders, CI config).

Commands (each prints one JSON value):
  init <manual> --repo KEY=PATH [--repo ...] [--commit KEY=SHA] [--before ISO-TIME]
        add a block to a manual that has none: one entry per <section id>, each `[]`. Each repo's
        commit is --commit if given, else the last first-parent commit before --before, else
        before the manual's own first commit in Git, else HEAD. The output says which rule was used.
  check <manual> [--full]
        what changed in each repo since its recorded commit (first-parent PR log), which sections
        that touches, summary sections to re-read, and uncovered files grouped by folder
  validate <manual>
        the block, the page's sections, the contents links and every source agree with each other
        and with the repos at HEAD
  stamp <manual>
        validate, then record each repo's HEAD and today's date in the block and in every
        <span data-manual="commit:<repo>"> and <span data-manual="date"> (add data-format="short"
        for "Dec 2026"). Re-read the page before editing it again.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

BLOCK = re.compile(r'(<script type="application/json" id="manual-sources">)(.*?)(</script>)', re.S)
DEFAULT_IGNORE = [
    "**/test/", "**/tests/", "**/__tests__/", "**/__mocks__/", "**/fixtures/", "**/*.test.*", "**/*.spec.*",
    "**/*_test.dart", "**/*_test.go", "**/package-lock.json", "**/yarn.lock", "**/pnpm-lock.yaml",
    "**/pubspec.lock", "**/*.lock", "**/locales/", "**/i18n/**/*.json", "**/lang/**/*.json", "**/l10n/",
    "**/*.arb", "ios/", "android/", "macos/", "windows/", "linux/", "web/icons/", ".github/", ".husky/",
    "**/*.snap", "**/*.png", "**/*.jpg", "**/*.svg", "**/*.ico", "**/*.webp",
]
SUMMARY = "summary"


def out(value, code=0):
    print(json.dumps(value, indent=2))
    sys.exit(code)


def fail(message):
    out({"ok": False, "error": message}, 1)


def git(repo, *args, check=True):
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if check and done.returncode != 0:
        raise RuntimeError(done.stderr.strip() or f"git {' '.join(args)} failed")
    return done.stdout.strip() if check else done


def compile_pattern(pattern):
    """`*` and `?` stay in one folder, `**` crosses folders, a trailing `/` means the whole folder."""
    if pattern.endswith("/"):
        pattern += "**"
    regex, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            regex, i = regex + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            regex, i = regex + ".*", i + 2
        elif pattern[i] == "*":
            regex, i = regex + "[^/]*", i + 1
        elif pattern[i] == "?":
            regex, i = regex + "[^/]", i + 1
        else:
            regex, i = regex + re.escape(pattern[i]), i + 1
    return re.compile(regex + r"\Z")


def matcher(patterns):
    compiled = [compile_pattern(p) for p in patterns]
    return lambda path: any(c.match(path) for c in compiled)


def read(manual):
    try:
        return open(manual, encoding="utf-8").read()
    except OSError as error:
        fail(f"cannot read {manual}: {error}")


def load(manual):
    html = read(manual)
    found = BLOCK.search(html)
    if not found:
        fail("no manual-sources block; run `init` first")
    try:
        data = json.loads(found.group(2))
    except json.JSONDecodeError as error:
        fail(f"manual-sources block is not valid JSON: {error}")
    base = os.path.dirname(os.path.abspath(manual))
    repos = {name: dict(entry, abspath=os.path.normpath(os.path.join(base, entry["path"]))) for name, entry in data.get("repos", {}).items()}
    return html, found, data, repos


def dump(data):
    """One line per repo and per section, so a stamp changes only the lines that moved."""
    lines = ["{" + f'"generated": {json.dumps(data.get("generated"))},', ' "repos": {']
    repos = list(data.get("repos", {}).items())
    lines += [f"  {json.dumps(k)}: {json.dumps(v)}" + ("," if i < len(repos) - 1 else "") for i, (k, v) in enumerate(repos)]
    lines.append(" },")
    if data.get("ignore"):
        lines.append(f' "ignore": {json.dumps(data["ignore"])},')
    lines.append(' "sections": {')
    sections = list(data.get("sections", {}).items())
    lines += [f"  {json.dumps(k)}: {json.dumps(v)}" + ("," if i < len(sections) - 1 else "") for i, (k, v) in enumerate(sections)]
    lines.append(" }}")
    return "\n".join(lines)


def split(source):
    if ":" not in source:
        raise ValueError(f"source {source!r} has no '<repo>:' prefix")
    return source.split(":", 1)


def page_sections(html):
    return re.findall(r'<section[^>]*\bid="([^"]+)"', html)


def nav_links(html):
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", html, re.S)
    return re.findall(r'href="#([^"]+)"', nav.group(1)) if nav else []


def own_paths(manual, repo_abspath):
    """The manual's folder inside this repo, if it lives there: never dirty, never uncovered."""
    folder = os.path.dirname(os.path.abspath(manual))
    rel = os.path.relpath(folder, repo_abspath)
    return None if rel.startswith("..") else ("" if rel == "." else rel + "/")


def group(files, depth=2):
    counts = {}
    for f in files:
        key = "/".join(f.split("/")[:depth]) + ("/" if f.count("/") >= depth else "")
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


# --- check ---------------------------------------------------------------------------------------

def check(manual, full):
    _, _, data, repos = load(manual)
    sections = data.get("sections", {})
    ignored = matcher(DEFAULT_IGNORE + data.get("ignore", []))
    result = {"ok": True, "manual": manual, "generated": data.get("generated"), "repos": {}, "staleSections": {},
              "summarySections": [s for s, v in sections.items() if v == SUMMARY], "uncovered": {}}
    anything = False
    for name, repo in repos.items():
        where = repo["abspath"]
        try:
            head = git(where, "rev-parse", "--short", "HEAD")
        except RuntimeError as error:
            result["ok"] = False
            result["repos"][name] = {"error": f"not a Git repository at {where}: {error}"}
            continue
        if git(where, "cat-file", "-e", repo["commit"] + "^{commit}", check=False).returncode != 0:
            result["ok"] = False
            result["repos"][name] = {"error": f"recorded commit {repo['commit']} not found; fetch, or choose another baseline"}
            continue
        ancestor = git(where, "merge-base", "--is-ancestor", repo["commit"], "HEAD", check=False).returncode == 0
        changed = [f for f in git(where, "diff", "--name-only", repo["commit"], "HEAD").splitlines() if f]
        all_commits = int(git(where, "rev-list", "--count", f"{repo['commit']}..HEAD") or 0)
        first_parent = [c for c in git(where, "log", "--first-parent", "--format=%h %s", f"{repo['commit']}..HEAD").splitlines() if c]
        own = own_paths(manual, where)
        status = git(where, "status", "--porcelain", check=False).stdout.splitlines()
        dirty = [l[3:] for l in status if l and not (own is not None and l[3:].startswith(own))]
        entry = {"recorded": repo["commit"], "head": head, "firstParentCommits": len(first_parent), "allCommits": all_commits,
                 "log": first_parent[:40], "logTruncated": len(first_parent) > 40, "changedFiles": len(changed),
                 "uncommittedChanges": len(dirty)}
        if not ancestor:
            entry["warning"] = "recorded commit is not an ancestor of HEAD (another branch, or history rewritten); the diff compares two lines of work"
        result["repos"][name] = entry
        anything = anything or bool(changed)
        covered = set()
        for section, sources in sections.items():
            if not isinstance(sources, list):
                continue
            pats = [p for r, p in map(split, sources) if r == name]
            if not pats:
                continue
            hit = matcher(pats)
            hits = [f for f in changed if hit(f)]
            if hits:
                result["staleSections"].setdefault(section, []).extend(f"{name}:{f}" for f in hits)
                covered.update(hits)
        rest = [f for f in changed if f not in covered and not ignored(f) and not (own is not None and f.startswith(own))]
        if rest:
            result["uncovered"][name] = {"files": len(rest), "byFolder": dict(list(group(rest).items())[:25])}
            if full or len(rest) <= 30:
                result["uncovered"][name]["list"] = rest
    for section, files in result["staleSections"].items():
        if len(files) > 30 and not full:
            result["staleSections"][section] = files[:30] + [f"... and {len(files) - 30} more (--full)"]
    if not anything:
        result["summarySections"] = []
    total = sum(r.get("firstParentCommits", 0) for r in result["repos"].values())
    mapped = len([v for v in sections.values() if isinstance(v, list) and v])
    if total > 100 or (mapped and len(result["staleSections"]) >= 0.8 * mapped):
        result["advice"] = "far behind: treat this as a full re-verification, one scout per section, not a diff read"
    result["upToDate"] = result["ok"] and not anything
    out(result)


# --- validate ------------------------------------------------------------------------------------

def problems_of(html, data, repos):
    problems, warnings = [], []
    sections = data.get("sections", {})
    on_page = page_sections(html)
    links = nav_links(html)
    problems += [f"section #{s} is on the page but has no entry in manual-sources" for s in on_page if s not in sections]
    problems += [f"manual-sources lists #{s}, which is not a section on the page" for s in sections if s not in on_page]
    problems += [f"contents link #{l} points at no section" for l in links if l not in on_page]
    problems += [f"section #{s} has no contents link" for s in on_page if s not in links]
    files = {}
    for name, repo in repos.items():
        try:
            git(repo["abspath"], "cat-file", "-e", repo["commit"] + "^{commit}")
            files[name] = git(repo["abspath"], "ls-files").splitlines()
        except RuntimeError as error:
            problems.append(f"repo {name} ({repo['abspath']}): {error}")
    for section, sources in sections.items():
        if sources == SUMMARY:
            continue
        if not isinstance(sources, list):
            problems.append(f"#{section}: value must be a list of sources, [] or \"summary\"")
            continue
        for source in sources:
            try:
                repo_name, pattern = split(source)
            except ValueError as error:
                problems.append(f"#{section}: {error}")
                continue
            if repo_name not in repos:
                problems.append(f"#{section}: source {source} names unknown repo {repo_name}")
            elif repo_name in files and not any(compile_pattern(pattern).match(f) for f in files[repo_name]):
                if os.path.exists(os.path.join(repos[repo_name]["abspath"], pattern.rstrip("/"))):
                    problems.append(f"#{section}: {source} exists but Git does not track it (ignored or new), so changes to it are never seen; cite it in prose instead")
                else:
                    problems.append(f"#{section}: source {source} matches no tracked file at HEAD")
    for name in repos:
        if f'data-manual="commit:{name}"' not in html:
            problems.append(f'no visible <span data-manual="commit:{name}"> for repo {name}')
    if 'data-manual="date"' not in html:
        problems.append('no visible <span data-manual="date">')
    if all(v == [] for v in sections.values()):
        warnings.append("every section is [] (snapshot); map sources before relying on check")
    return problems, warnings


def validate(manual):
    html, _, data, repos = load(manual)
    problems, warnings = problems_of(html, data, repos)
    out({"ok": not problems, "manual": manual, "sections": len(page_sections(html)), "problems": problems, "warnings": warnings}, 0 if not problems else 1)


# --- stamp ---------------------------------------------------------------------------------------

def stamp(manual):
    html, found, data, repos = load(manual)
    problems, _ = problems_of(html, data, repos)
    if problems:
        out({"ok": False, "error": "validate found problems; fix them before stamping", "problems": problems}, 1)
    today = datetime.date.today()
    data["generated"] = today.isoformat()
    heads = {}
    for name, repo in repos.items():
        heads[name] = git(repo["abspath"], "rev-parse", "--short", "HEAD")
        data["repos"][name]["commit"] = heads[name]
    html = html[: found.start(2)] + "\n" + dump(data) + "\n" + html[found.end(2):]
    for name, head in heads.items():
        html = re.sub(rf'(<span data-manual="commit:{re.escape(name)}"[^>]*>)[^<]*(</span>)', rf"\g<1>{head}\g<2>", html)
    long_label = f"{today.day} {today.strftime('%B %Y')}"
    short_label = today.strftime("%b %Y")
    html = re.sub(r'(<span data-manual="date" data-format="short">)[^<]*(</span>)', rf"\g<1>{short_label}\g<2>", html)
    html = re.sub(r'(<span data-manual="date">)[^<]*(</span>)', rf"\g<1>{long_label}\g<2>", html)
    open(manual, "w", encoding="utf-8").write(html)
    out({"ok": True, "manual": manual, "generated": data["generated"], "commits": heads, "note": "file rewritten: Read it again before the next Edit"})


# --- init ----------------------------------------------------------------------------------------

def manual_birth(manual):
    folder = os.path.dirname(os.path.abspath(manual))
    done = git(folder, "log", "--diff-filter=A", "--follow", "--format=%aI", "--", os.path.basename(manual), check=False)
    stamps = done.stdout.split() if done.returncode == 0 else []
    return stamps[-1] if stamps else None


def init(manual, repo_args, commit_args, before):
    html = read(manual)
    if BLOCK.search(html):
        fail("the manual already has a manual-sources block")
    base = os.path.dirname(os.path.abspath(manual))
    commits = dict(a.split("=", 1) for a in commit_args)
    birth = before or manual_birth(manual)
    repos, how = {}, {}
    for arg in repo_args:
        if "=" not in arg:
            fail(f"--repo {arg!r} must be KEY=PATH")
        key, path = arg.split("=", 1)
        where = os.path.normpath(os.path.join(base, path))
        try:
            if key in commits:
                sha, rule = git(where, "rev-parse", "--short", commits[key]), "given"
            elif birth:
                sha = git(where, "rev-list", "-1", "--first-parent", f"--before={birth}", "HEAD")
                sha, rule = git(where, "rev-parse", "--short", sha), f"last first-parent commit before {birth}"
            else:
                sha, rule = git(where, "rev-parse", "--short", "HEAD"), "HEAD (manual not in Git and no --before)"
        except RuntimeError as error:
            fail(f"repo {key} at {where}: {error}")
        repos[key], how[key] = {"path": path, "commit": sha}, rule
    data = {"generated": datetime.date.today().isoformat(), "repos": repos, "sections": {s: [] for s in page_sections(html)}}
    block = f'<script type="application/json" id="manual-sources">\n{dump(data)}\n</script>\n\n'
    at = html.rfind("<script>")
    at = at if at >= 0 else html.rfind("</body>")
    html = html[:at] + block + html[at:]
    open(manual, "w", encoding="utf-8").write(html)
    out({"ok": True, "manual": manual, "commits": {k: v["commit"] for k, v in repos.items()}, "chosenBy": how,
         "next": "fill each section's sources (or \"summary\"), add data-manual commit and date spans, then validate"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init"); p.add_argument("manual"); p.add_argument("--repo", action="append", required=True)
    p.add_argument("--commit", action="append", default=[]); p.add_argument("--before")
    p = sub.add_parser("check"); p.add_argument("manual"); p.add_argument("--full", action="store_true")
    p = sub.add_parser("validate"); p.add_argument("manual")
    p = sub.add_parser("stamp"); p.add_argument("manual")
    args = parser.parse_args()
    if args.command == "init":
        init(args.manual, args.repo, args.commit, args.before)
    elif args.command == "check":
        check(args.manual, args.full)
    elif args.command == "validate":
        validate(args.manual)
    else:
        stamp(args.manual)
