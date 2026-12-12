#!/usr/bin/env python3
"""Evidence for the tune-instructions skill: what instructions an agent loads in a project, and how agents behaved there.

  inventory <root>             instruction files, load chains, skills, agents, settings, MCP servers, drift, dead paths
  history <root> [--days N]    Claude Code (with subagents) and Codex transcripts, by message date: where sessions start
                               and edit, corrections newest first, tool errors, policy blocks, tool and skill use

Prints JSON, or a short digest with --summary. Never prints the contents of .mcp.json, .env or settings values beyond names and counts.
"""
import argparse
import collections
import datetime
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "bin", "obj", "dist", "build", ".next", ".turbo", "vendor", "tmp",
             "coverage", ".dart_tool", "Pods", "worktrees", "__pycache__", ".venv", "venv"}
RULE_NAMES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md", "GEMINI.md"}
DRIFT_NAMES = {"settings.json", ".mcp.json", "cli-tools.json", "launch.json"}
LOADERS = {
    "claude": ("CLAUDE.md", "CLAUDE.local.md"),
    "codex": ("AGENTS.override.md", "AGENTS.md"),
}
BUILTIN_COMMANDS = {"add-dir", "agents", "clear", "compact", "config", "context", "cost", "doctor", "fast", "help", "hooks",
                    "init", "login", "logout", "loop", "mcp", "memory", "model", "permissions", "plugin", "resume",
                    "review", "rewind", "schedule", "status", "usage"}
GUIDE_LINES = {"root": 200, "nested": 150, "chain": 400, "skill": 250, "description": 1024}
PATH_EXT = (".md", ".json", ".mjs", ".js", ".ts", ".tsx", ".py", ".sh", ".yml", ".yaml", ".toml", ".cs", ".dart")
CORRECTION_ANYWHERE = re.compile(
    r"\b(i (?:already )?(?:told|asked) you|i said\b|why (?:did|didn'?t|are|do|would) you|you should(?:n'?t)? have|"
    r"you (?:forgot|missed|ignored|didn'?t)|not what i (?:asked|said|wanted|meant)|that'?s (?:not right|wrong|not what)|"
    r"how many times|again you|you keep|i meant\b|not like that)", re.I)
CORRECTION_START = re.compile(
    r"\s*(?:no\b[,.!\s]|nope\b|wrong\b|incorrect\b|undo\b|revert (?:that|it|this)|wait\b|hold on\b|"
    r"stop\b(?!\s+(?:the|all|every|any)\b)|don'?t\b|do not\b|never\b|please don'?t\b)", re.I)
SECRETISH = re.compile(r"[A-Za-z0-9_\-+=]{40,}|[\w.+-]+@[\w-]+\.[\w.]+")


def home():
    return Path(os.environ.get("HOME") or Path.home())


def tilde(p):
    s = str(p)
    h = str(home())
    return "~" + s[len(h):] if s.startswith(h + "/") else s


def digest(p):
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    except OSError:
        return None


def read(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def walk(root, max_depth=4):
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        rel = Path(dirpath).relative_to(root)
        depth = len(rel.parts)
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not (d.startswith(".") and d not in (".claude", ".github", ".cursor"))]
        if depth >= max_depth:
            dirnames[:] = []
        yield Path(dirpath), filenames


def measure(p):
    text = read(p)
    lines = text.splitlines()
    return {
        "lines": len(lines),
        "words": len(text.split()),
        "tokens_est": len(text) // 4,
        "headings": sum(1 for l in lines if l.startswith("#")),
        "imports": re.findall(r"(?m)^\s*@(\S+)", text),
    }


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    out = {}
    if not m:
        return out
    key = None
    for line in m.group(1).splitlines():
        km = re.match(r"([A-Za-z_-]+):\s*(.*)", line)
        if km:
            key = km.group(1)
            out[key] = km.group(2).strip().strip('"').strip("'")
        elif key and line.startswith(" "):
            out[key] += " " + line.strip()
    return out


def path_tokens(text):
    found = set(re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text))
    found |= set(re.findall(r"`([^`\s]+)`", text))
    keep = []
    for t in found:
        if t.startswith(("http:", "https:", "mailto:", "$", "-", "<", "@", "origin/", "refs/")) or any(c in t for c in "*{}<>|\"'=:,;()[]%"):
            continue
        if "/" not in t.rstrip("/") or (t.startswith("/") and not t.startswith("/Users/")):
            continue
        if re.match(r"^[\w.-]+/[\w.-]+@", t):
            continue
        keep.append(t)
    return keep


def skill_dirs():
    out = []
    for base in (home() / ".claude/skills", home() / ".agents/skills"):
        if base.is_dir():
            out += [d for d in base.iterdir() if d.is_dir()]
    return out


def resolve(token, bases):
    t = token.rstrip("/.")
    if t.startswith("~/"):
        return (home() / t[2:]).exists()
    if t.startswith("/"):
        return Path(t).exists()
    if any((b / t).exists() for b in bases):
        return True
    return any(f.endswith("/" + t) or f == t or ("/" + t + "/") in f or f.startswith(t + "/") for f in tracked_files(bases))


_TRACKED = {}


def tracked_files(bases):
    out = []
    for b in bases:
        top = git_top(b)
        if not top:
            continue
        if top not in _TRACKED:
            try:
                r = subprocess.run(["git", "-C", str(top), "ls-files"], capture_output=True, text=True, timeout=60)
                _TRACKED[top] = r.stdout.splitlines()
            except (OSError, subprocess.SubprocessError):
                _TRACKED[top] = []
        out += _TRACKED[top]
    return out


def find_repos(root):
    repos = []
    for d in sorted(Path(root).iterdir()) if Path(root).is_dir() else []:
        if d.is_dir() and (d / ".git").exists() and d != Path(root):
            repos.append(d)
    return repos


def skills_in(folder):
    out = []
    if not folder.is_dir():
        return out
    for s in sorted(folder.iterdir()):
        f = s / "SKILL.md"
        if not f.exists():
            continue
        text = read(f)
        fm = frontmatter(text)
        refs = sorted(str(p.relative_to(s)) for p in s.rglob("*") if p.is_file() and p.name != "SKILL.md" and "/." not in str(p))
        out.append({
            "name": fm.get("name", s.name),
            "dir": tilde(s.resolve()),
            "linked": s.is_symlink(),
            "manual": fm.get("disable-model-invocation", "").lower() == "true",
            "description_chars": len(fm.get("description", "")),
            "description": fm.get("description", "")[:300],
            "_description": fm.get("description", ""),
            "lines": len(text.splitlines()),
            "files": refs[:40],
            "_text": text,
            "_dir": s,
        })
    return out


def settings_summary(p):
    try:
        d = json.loads(read(p) or "{}")
    except json.JSONDecodeError:
        return {"error": "not valid JSON"}
    perms = d.get("permissions", {}) or {}
    hooks = []
    for event, entries in (d.get("hooks") or {}).items():
        for e in entries or []:
            for h in e.get("hooks", []):
                hooks.append({"event": event, "matcher": e.get("matcher", ""), "command": h.get("command", "")[:160]})
    am = d.get("autoMode") or {}
    return {
        "defaultMode": perms.get("defaultMode"),
        "allow": len(perms.get("allow", []) or []),
        "ask": len(perms.get("ask", []) or []),
        "deny": len(perms.get("deny", []) or []),
        "hooks": hooks,
        "enabledPlugins": sorted(k for k, v in (d.get("enabledPlugins") or {}).items() if v),
        "enabledMcpjsonServers": d.get("enabledMcpjsonServers"),
        "autoMode": {k: len(v) for k, v in am.items() if isinstance(v, list)},
    }


def mcp_names(p):
    try:
        return sorted((json.loads(read(p) or "{}").get("mcpServers") or {}).keys())
    except json.JSONDecodeError:
        return ["<invalid JSON>"]


def chain_for(root, start, agent):
    names = LOADERS[agent]
    files = []
    g = home() / (".claude/CLAUDE.md" if agent == "claude" else ".codex/AGENTS.md")
    if g.exists():
        files.append(g)
    stop = Path(root) if agent == "claude" else git_top(start) or Path(start)
    d = Path(start)
    dirs = []
    while True:
        dirs.append(d)
        if d == stop or d == d.parent or (agent == "claude" and d == Path(root).parent):
            break
        d = d.parent
    for d in reversed(dirs):
        for n in names:
            if (d / n).exists():
                files.append(d / n)
                if agent == "codex":
                    break
    return files


def git_top(start):
    d = Path(start)
    while d != d.parent:
        if (d / ".git").exists():
            return d
        d = d.parent
    return None


def inventory(root):
    root = Path(root).resolve()
    repos = find_repos(root)
    bases = [root] + repos
    rule_files, other_rules, drift = [], [], collections.defaultdict(list)
    for d, files in walk(root):
        for f in files:
            p = d / f
            rel = str(p.relative_to(root))
            if f in RULE_NAMES:
                entry = {"path": rel, **measure(p)}
                if p.is_symlink():
                    entry["symlink_to"] = os.readlink(p)
                rule_files.append(entry)
            elif d.name == "rules" and d.parent.name in (".claude", ".cursor") or rel == ".github/copilot-instructions.md":
                other_rules.append({"path": rel, **measure(p)})
            elif f == "opencode.json":
                try:
                    other_rules.append({"path": rel, "opencode_instructions": json.loads(read(p)).get("instructions")})
                except json.JSONDecodeError:
                    other_rules.append({"path": rel, "error": "not valid JSON"})
            if f in DRIFT_NAMES and (d.name == ".claude" or f == ".mcp.json") and len(Path(rel).parts) > 2 - (f == ".mcp.json"):
                drift[f].append((rel, digest(p)))

    findings = []
    texts = {}
    sdirs = skill_dirs()
    for e in other_rules:
        for inst in e.get("opencode_instructions") or []:
            if not any(c in inst for c in "*?") and not (root / inst).exists():
                findings.append({"kind": "missing-path", "where": e["path"], "detail": f"OpenCode instruction file {inst} does not exist at the root"})
    def missing(where, token, extra):
        note = ""
        cand = [b / token for b in extra + bases]
        if any(git_ignored(c) for c in cand[:3]):
            note = " (git-ignored path: may exist on other machines)"
        else:
            seen_in = in_git_history(token, bases)
            if seen_in:
                note = f" (in git history, last touched {seen_in}: moved or deleted?)"
        return {"kind": "missing-path", "where": where, "detail": token + note}

    flagged_masters = set()
    for e in rule_files:
        p = root / e["path"]
        texts[e["path"]] = read(p)
        top = len(Path(e["path"]).parts) == 1
        limit = GUIDE_LINES["root" if top else "nested"]
        target = p.resolve()
        if e["lines"] > limit and target not in flagged_masters:
            flagged_masters.add(target)
            where = e["path"] + (f" (master {target.relative_to(root) if str(target).startswith(str(root)) else tilde(target)})" if e.get("symlink_to") else "")
            findings.append({"kind": "over-guide", "where": where, "detail": f"{e['lines']} lines, guide {limit}"})
        for imp in e["imports"]:
            findings.append({"kind": "import-always-loaded", "where": e["path"], "detail": f"@{imp} inlines that file on every session"})
        for t in path_tokens(texts[e["path"]]):
            if t.startswith(PACKAGE_PREFIXES):
                continue
            if not resolve(t, [p.parent, p.resolve().parent] + bases + sdirs):
                findings.append(missing(e["path"], t, [p.parent]))
        if git_ignored(p):
            e["git_ignored"] = True

    readmes = []
    for b in bases:
        rp = b / "README.md"
        if rp.exists():
            readmes.append({"path": str(rp.relative_to(root)), **{k: v for k, v in measure(rp).items() if k in ("lines", "words")}})

    mem = home() / ".claude/projects" / encode(root) / "memory/MEMORY.md"
    mem_lines = min(measure(mem)["lines"], 200) if mem.exists() else 0
    starts = sorted({root} | set(repos) | {(root / e["path"]).parent for e in rule_files})
    chains = []
    for s in starts:
        row = {"start": str(s.relative_to(root)) or "."}
        for agent in LOADERS:
            files = chain_for(root, s, agent)
            row[agent] = {"files": [tilde(f) if not str(f).startswith(str(root)) else str(f.relative_to(root)) for f in files],
                          "lines": sum(measure(f)["lines"] for f in files)}
        project_lines = sum(measure(root / f)["lines"] for f in row["claude"]["files"] if not f.startswith("~"))
        row["claude"]["project_lines"] = project_lines
        row["claude"]["memory_lines"] = mem_lines
        if project_lines > GUIDE_LINES["chain"]:
            findings.append({"kind": "heavy-chain", "where": row["start"], "detail": f"Claude Code loads {project_lines} project lines before the first prompt, guide {GUIDE_LINES['chain']}"})
        if row["claude"]["files"] and not any(not f.startswith("~") for f in row["codex"]["files"]):
            if any(not f.startswith("~") for f in row["claude"]["files"]):
                findings.append({"kind": "codex-blind", "where": row["start"], "detail": "Codex started here loads no project rules (no AGENTS.md on its path)"})
        chains.append(row)

    def hook_name(cmd):
        return Path((cmd.split() or [""])[-1].strip("\"'")).name

    hooks_src = {(h["event"], h["matcher"], hook_name(h["command"])) for h in
                 settings_summary(root / ".claude/settings.json").get("hooks", [])} if (root / ".claude/settings.json").exists() else set()
    for r in repos:
        sp = r / ".claude/settings.json"
        if sp.exists() and hooks_src:
            have = {(h["event"], h["matcher"], hook_name(h["command"])) for h in settings_summary(sp).get("hooks", [])}
            gone = sorted(h[2] for h in hooks_src - have)
            if gone:
                findings.append({"kind": "hook-gap", "where": str(sp.relative_to(root)),
                                 "detail": f"hooks in the workspace settings missing from this copy: {', '.join(gone)}"})
    src_mcp = set(mcp_names(root / ".mcp.json")) if (root / ".mcp.json").exists() else set()
    for r in repos:
        mp = r / ".mcp.json"
        if mp.exists() and src_mcp and set(mcp_names(mp)) != src_mcp:
            findings.append({"kind": "copy-drift", "where": str(mp.relative_to(root)),
                             "detail": f"servers differ from the workspace .mcp.json: {sorted(set(mcp_names(mp)) ^ src_mcp)}"})
    for name, items in drift.items():
        hashes = {h for _, h in items}
        if len(items) > 1 and len(hashes) > 1:
            groups = collections.defaultdict(list)
            for rel, h in items:
                groups[h].append(rel)
            findings.append({"kind": "copy-drift", "where": name, "detail": [sorted(v) for v in groups.values()]})

    project_skills = []
    for base in [root] + repos:
        for folder in (base / ".claude/skills", base / ".agents/skills"):
            for s in skills_in(folder):
                s["owner"] = str(base.relative_to(root)) or "."
                project_skills.append(s)
    global_skills = {s["name"]: s for s in skills_in(home() / ".claude/skills")}
    seen = collections.defaultdict(set)
    real = set()
    sources = list(texts.items()) + [(f"skill {s['name']}", s["_text"]) for s in project_skills] + \
        [(r["path"], read(root / r["path"])) for r in readmes]
    for path, text in sources:
        target = (root / path).resolve() if not path.startswith("skill ") else path
        if target in real:
            continue
        real.add(target)
        for line in text.splitlines():
            n = norm_line(line)
            if n:
                seen[n].add(path)
    for e in rule_files:
        e["lines_shared"] = sum(1 for line in texts[e["path"]].splitlines() if len(seen.get(norm_line(line), ())) > 1)
    all_rule_text = "\n".join(texts.values())
    known = {s["name"] for s in project_skills} | set(global_skills)
    for s in project_skills:
        mentioned = [p for p, t in texts.items() if re.search(r"(?<![\w-])" + re.escape(s["name"]) + r"(?![\w-])", t)]
        s["mentioned_in"] = mentioned
        if s["lines"] > GUIDE_LINES["skill"]:
            findings.append({"kind": "over-guide", "where": s["dir"], "detail": f"SKILL.md {s['lines']} lines, guide {GUIDE_LINES['skill']}"})
        if s["description_chars"] > GUIDE_LINES["description"]:
            findings.append({"kind": "long-description", "where": s["name"], "detail": f"{s['description_chars']} characters"})
        if not s["manual"] and not re.search(r"\b(use|when|before|after|whenever)\b", s["_description"], re.I):
            findings.append({"kind": "no-trigger", "where": s["name"], "detail": "description does not say when to use it"})
        for t in path_tokens(s["_text"]):
            if t.startswith(PACKAGE_PREFIXES):
                continue
            if not resolve(t, [s["_dir"], s["_dir"].resolve(), root] + repos + sdirs):
                findings.append(missing(f"skill {s['name']}", t, [s["_dir"]]))
    for slash in sorted(set(re.findall(r"(?i)(?:run|type|invoke|use|load|call|start|skill)\s+`/([a-z][a-z0-9-]{2,})(?:\s[^`]*)?`", all_rule_text))):
        if slash not in known and slash not in BUILTIN_COMMANDS and not (root / slash).exists():
            findings.append({"kind": "unknown-slash", "where": "rule files", "detail": f"/{slash} names no installed skill or built-in command"})
    known_scripts = scripts_known(bases)
    for label, text in list(texts.items()) + [(f"skill {s['name']}", s["_text"]) for s in project_skills] + \
            [(r["path"], read(root / r["path"])) for r in readmes]:
        for ref in sorted(script_refs(text)):
            if ref not in known_scripts:
                findings.append({"kind": "unknown-script", "where": label, "detail": f"`{ref}` is in no package.json scripts or Makefile target"})
    for r in readmes:
        rp = root / r["path"]
        for t in path_tokens(read(rp)):
            if not t.startswith(PACKAGE_PREFIXES) and not resolve(t, [rp.parent] + bases):
                findings.append(missing(r["path"], t, [rp.parent]))
        r["shared_with_rules"] = sorted({p for line in read(rp).splitlines() for p in seen.get(norm_line(line), ()) if p != r["path"]})
        r["last_commit"] = last_commit(rp) or ("git-ignored" if git_ignored(rp) else None)
        r["commits_since_in_repo"] = commits_since(rp)
        r["unmentioned"] = readme_unmentioned(rp, root)

    dups = sorted(([n[:140], sorted(ps)] for n, ps in seen.items() if len(ps) > 1), key=lambda x: -len(x[1]))
    for s in project_skills:
        s.pop("_text"), s.pop("_dir"), s.pop("_description")

    agents = []
    for folder in [root / ".claude/agents", home() / ".claude/agents"]:
        if folder.is_dir():
            for f in sorted(folder.glob("*.md")):
                fm = frontmatter(read(f))
                agents.append({"name": fm.get("name", f.stem), "path": tilde(f), "model": fm.get("model"), "tools": fm.get("tools", "")[:200]})

    settings = {}
    for p in [home() / ".claude/settings.json", root / ".claude/settings.json", root / ".claude/settings.local.json"] + \
             [r / ".claude/settings.json" for r in repos] + [r / ".claude/settings.local.json" for r in repos]:
        if p.exists():
            settings[tilde(p) if not str(p).startswith(str(root)) else str(p.relative_to(root))] = settings_summary(p)
    mcp = {}
    for p in [root / ".mcp.json"] + [r / ".mcp.json" for r in repos]:
        if p.exists():
            mcp[str(p.relative_to(root))] = mcp_names(p)
    try:
        cj = json.loads(read(home() / ".claude.json") or "{}")
        mcp["~/.claude.json (user)"] = sorted((cj.get("mcpServers") or {}).keys())
        proj = (cj.get("projects") or {}).get(str(root), {})
        mcp["~/.claude.json (this project)"] = sorted((proj.get("mcpServers") or {}).keys())
    except json.JSONDecodeError:
        pass
    manifests = {}
    for p in [root / ".claude/cli-tools.json"]:
        if p.exists():
            try:
                d = json.loads(read(p))
                manifests[str(p.relative_to(root))] = {"keys": sorted(d), "rules": d.get("rules"),
                                                       "tools": sorted((d.get("tools") or {}).keys()) if isinstance(d.get("tools"), dict) else len(d.get("tools") or [])}
            except json.JSONDecodeError:
                manifests[str(p.relative_to(root))] = {"error": "not valid JSON"}

    return {
        "root": str(root),
        "repos": [str(r.relative_to(root)) for r in repos],
        "rule_files": rule_files,
        "other_rule_sources": other_rules,
        "load_chains": chains,
        "duplicate_lines": dups[:60],
        "readmes": readmes,
        "project_skills": project_skills,
        "global_skills": [{"name": n, "manual": s["manual"], "description_chars": s["description_chars"]} for n, s in sorted(global_skills.items())],
        "agents": agents,
        "settings": settings,
        "mcp_servers": mcp,
        "manifests": manifests,
        "memory_index": {"path": tilde(mem), "lines": measure(mem)["lines"]} if mem.exists() else None,
        "profile": find_profile(root),
        "findings": findings,
    }


PROFILES = Path(__file__).resolve().parent.parent / "references" / "projects"


def find_profile(root):
    if not PROFILES.is_dir():
        return None
    for f in sorted(PROFILES.glob("*.md")):
        m = re.search(r"(?m)^Applies to:(.*(?:\n(?!\n).*)*)", read(f))
        if m and root.name in re.findall(r"`([^`]+)`", m.group(1)):
            return str(f)
    return None


def norm_line(line):
    n = re.sub(r"[^\w\s]", " ", line.strip().lstrip("-*0123456789. ").lower())
    n = re.sub(r"\s+", " ", n).strip()
    if len(n) < 50 or line.strip().startswith(("|", "#", "```")):
        return None
    return n


def readme_unmentioned(readme, root):
    text = read(readme)
    folder = readme.parent
    names = {}
    try:
        names["package.json scripts"] = sorted((json.loads(read(folder / "package.json") or "{}").get("scripts") or {}).keys())
    except json.JSONDecodeError:
        pass
    try:
        launch = [c.get("name", "") for c in (json.loads(read(folder / ".claude/launch.json") or "{}").get("configurations") or [])]
    except json.JSONDecodeError:
        launch = []
    names[".claude/launch.json"] = sorted(set(n for n in launch if n))
    for dc in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"):
        body = read(folder / dc)
        if body:
            m = re.search(r"(?ms)^services:\s*\n(.*?)(?=^\S|\Z)", body)
            names[dc + " services"] = re.findall(r"(?m)^  ([\w.-]+):\s*$", m.group(1)) if m else []
    out = {}
    for kind, items in names.items():
        gone = [n for n in items if not re.search(r"(?<![\w:-])" + re.escape(n) + r"(?![\w-])", text)]
        if gone:
            out[kind] = gone
    return out


def last_commit(p):
    top = git_top(Path(p).parent)
    if not top:
        return None
    try:
        r = subprocess.run(["git", "-C", str(top), "log", "-1", "--format=%as", "--", str(p)], capture_output=True, text=True, timeout=20)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def commits_since(p):
    top = git_top(Path(p).parent)
    when = last_commit(p)
    if not top or not when:
        return None
    try:
        r = subprocess.run(["git", "-C", str(top), "rev-list", "--count", f"--since={when}", "HEAD", "--",
                            "package.json", "Makefile", "*.csproj", "pubspec.yaml", "docker-compose.yml", "scripts", ".env.example"],
                           capture_output=True, text=True, timeout=20)
        return int(r.stdout.strip() or 0)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def git_ignored(p):
    top = git_top(Path(p).parent)
    if not top:
        return False
    try:
        r = subprocess.run(["git", "-C", str(top), "check-ignore", "-q", "--no-index", str(p)], capture_output=True, timeout=20)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def in_git_history(token, bases):
    for b in bases:
        top = git_top(b)
        if not top:
            continue
        try:
            r = subprocess.run(["git", "-C", str(top), "log", "--all", "-1", "--format=%h %as", "--", f"*{token.rstrip('/')}*"],
                               capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.stdout.strip():
            return r.stdout.strip()
    return None


PACKAGE_PREFIXES = ("next/", "react/", "node:", "@", "i18n/", "dart:", "package:", "System.", "Microsoft.")
PM_BUILTINS = {"install", "i", "add", "remove", "exec", "dlx", "run", "-C", "--filter", "-r", "-w", "why", "list", "ls",
               "update", "up", "audit", "outdated", "store", "link", "unlink", "rebuild", "prune", "publish", "pack",
               "init", "create", "config", "env", "--version", "-v", "ci", "x", "test" }


def scripts_known(bases):
    names = set()
    for b in bases:
        for pj in [b / "package.json"] + [p for p in b.glob("*/package.json")] + [p for p in b.glob("*/*/package.json")]:
            if "node_modules" in pj.parts:
                continue
            try:
                names |= set((json.loads(read(pj) or "{}").get("scripts") or {}).keys())
            except json.JSONDecodeError:
                pass
        for mf in [b / "Makefile"] + list(b.glob("*/Makefile")) + list(b.glob("*/*/Makefile")):
            if "node_modules" not in mf.parts and "tmp" not in mf.relative_to(b).parts:
                names |= {"make " + m for m in re.findall(r"(?m)^([\w.-]+):", read(mf))}
    return names


def script_refs(text):
    refs = set()
    for m in re.finditer(r"`([^`]+)`", text):
        cmd = m.group(1)
        for pm in re.finditer(r"(?:^|[;&|]\s*)(?:npm run|pnpm(?: run)?|yarn(?: run)?)\s+([\w:.-]+)", cmd.strip()):
            if pm.group(1) not in PM_BUILTINS and not pm.group(1).startswith("-"):
                refs.add(pm.group(1))
        mk = re.match(r"\s*make\s+(?:-C\s+\S+\s+)?(\w[\w.-]*)", cmd)
        if mk:
            refs.add("make " + mk.group(1))
    return refs


def encode(path):
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def clip(s, n=300):
    s = SECRETISH.sub("<redacted>", re.sub(r"\s+", " ", s or "").strip())
    return s[:n] + ("…" if len(s) > n else "")


def user_texts(content):
    if isinstance(content, str):
        return [content]
    return [b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") in ("text", "input_text")]


def genuine(text):
    t = text.strip()
    return bool(t) and not t.startswith(("<", "# AGENTS.md", "Caveat:", "[Request interrupted", "This session is being continued", "Background (from"))


ANSWER_ACTIONS = ("mcp__ccd_turn__wrap_up", "AskUserQuestion", "mcp__ccd_turn__update_plan", "ExitPlanMode")


def is_correction(text, last_action=""):
    head = text.strip()[:200]
    if CORRECTION_ANYWHERE.search(head):
        return True
    if not CORRECTION_START.match(head):
        return False
    return len(head.split()) > 4 or not last_action.startswith(ANSWER_ACTIONS)


EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch", "edit_file", "write_file"}
SHELL_TOOLS = {"Bash", "shell", "exec_command", "local_shell", "local_shell_call"}
POLICY = re.compile(r"auto mode|classifier|hook error|Blocked:|blocked by|Permission for this|safety check|doesn't want to proceed|did not confirm|user rejected", re.I)
RETRY = re.compile(r"gave no verdict|no verdict|reviewed this call without|changed this call's input after", re.I)
ERROR_WORDS = re.compile(r"error|fail|not found|no such|denied|cannot|can't|refus|invalid|exit code|does not exist|not available|timed out", re.I)
WRAPPERS = ("npm", "pnpm", "git", "node", "python3", "npx", "dotnet", "make", "gh", "az", "docker", "agent-test", "flutter", "yarn")


SKIP_HEADS = {"cd", "export", "set", "true", "then", "else", "fi", "do", "done", "{", "}", "(", ")", "esac", "in"}


def shell_heads(cmd):
    if isinstance(cmd, list):
        cmd = cmd[-1] if cmd[:1] in (["bash"], ["zsh"], ["sh"]) or cmd[1:2] in (["-lc"], ["-c"]) else " ".join(cmd)
    s = str(cmd).split("<<")[0]
    for _ in range(4):
        s = re.sub(r"\$\([^()]*\)|`[^`]*`", "SUB", s)
    heads = []
    for seg in re.split(r"&&|\|\||;|\n|\bthen\b|\bdo\b", s):
        seg = seg.split("|")[0]
        seg = re.sub(r"^\s*(?:[A-Za-z_][A-Za-z0-9_]*=(?:\"[^\"]*\"|'[^']*'|\S*)\s*)+", "", seg).strip()
        words = seg.split()
        while words and words[0] in ("sudo", "time", "env", "nohup", "!", "if", "while", "for", "elif"):
            words = words[1:] if words[0] != "for" else []
        if not words or words[0] in SKIP_HEADS or words[0].startswith(("-", "#", "$", ">", "<", "\"", "'")):
            continue
        w = words[0]
        if w == "sed":
            heads.append("sed -i" if any(x.startswith("-i") for x in words[1:3]) else "sed -n" if "-n" in words[1:3] else "sed")
        elif w == "cat":
            heads.append("cat >" if ">" in seg else "cat")
        elif w in WRAPPERS and len(words) > 1 and not words[1].startswith("-"):
            heads.append(f"{w} {words[1]}")
        else:
            heads.append(w)
    return heads


def target_of(inp):
    inp = inp or {}
    t = inp.get("file_path") or inp.get("path") or inp.get("command") or inp.get("cmd") or inp.get("skill") or inp.get("url") or ""
    if isinstance(t, list):
        t = " ".join(map(str, t))
    return clip(tilde(str(t)), 120)


def area_of(path, root):
    p = str(path)
    if p.startswith("~/"):
        p = str(home()) + p[1:]
    try:
        rel = Path(p).resolve().relative_to(root)
    except (ValueError, OSError):
        return "outside root"
    parts = rel.parts
    if len(parts) >= 4 and parts[0] == "tmp" and parts[1] == "worktrees":
        return f"tmp/worktrees/*/{parts[3]}" if len(parts) > 4 else "tmp/worktrees/*"
    if parts and parts[0] in (".claude",) and len(parts) > 2 and parts[1] == "worktrees":
        return ".claude/worktrees/*"
    return parts[0] if len(parts) > 1 else "."


def folder_of(path, root):
    a = area_of(path, root)
    if a in ("outside root", "."):
        return a
    p = str(path)
    if p.startswith("~/"):
        p = str(home()) + p[1:]
    parts = Path(p).resolve().relative_to(root).parts
    if a.startswith("tmp/worktrees/*/"):
        depth = 6 if parts[3] == root.name else 5
        return a + ("/" + "/".join(parts[4:depth]) if len(parts) > 5 else "")
    if a == ".claude/worktrees/*":
        return a + ("/" + "/".join(parts[3:5]) if len(parts) > 4 else "")
    return "/".join(parts[:2]) if len(parts) > 2 else a


def installed_skill(name, root):
    if ":" in name:
        return "plugin"
    for base in (home() / ".claude/skills", home() / ".agents/skills", root / ".claude/skills", root / ".agents/skills"):
        if (base / name / "SKILL.md").exists():
            return True
    return any((r / ".claude/skills" / name / "SKILL.md").exists() for r in find_repos(root))


class Session:
    def __init__(self, host, sid, path):
        self.host, self.sid, self.path = host, sid, path
        self.first = self.last = None
        self.start = None
        self.edits = collections.Counter()
        self.folders = collections.Counter()
        self.markers = collections.Counter()
        self.corrections = 0
        self.subagents = 0
        self.prompts = 0
        self.lines = 0


class Tally:
    def __init__(self, root, since, markers):
        self.root, self.since, self.marker_list = root, since, markers
        self.sessions = {}
        self.prompts = 0
        self.seen_uuids = set()
        self.corrections = []
        self.errors = collections.Counter()
        self.error_examples = {}
        self.policy = collections.Counter()
        self.policy_examples = {}
        self.tools = collections.Counter()
        self.mcp = collections.Counter()
        self.skills = collections.Counter()
        self.skill_last = {}
        self.bash = collections.Counter()
        self.docs_read = collections.Counter()
        self.edits = collections.Counter()
        self.folders = collections.Counter()
        self.markers = collections.Counter()
        self.retries = collections.Counter()
        self.retry_examples = {}

    def in_window(self, ts):
        return bool(ts) and ts[:10] >= self.since

    def touch(self, s, ts, cwd=None):
        if not self.in_window(ts):
            return False
        s.lines += 1
        s.first = min(s.first or ts, ts)
        s.last = max(s.last or ts, ts)
        if cwd and not s.start:
            s.start = "." if cwd == str(self.root) else area_of(cwd + "/x", self.root)
            if s.start == "outside root":
                s.start = tilde(cwd)
        return True

    def tool(self, s, name, inp, ts):
        inp = inp if isinstance(inp, dict) else {}
        self.tools[name] += 1
        if name.startswith("mcp__"):
            self.mcp[name.split("__")[1]] += 1
        fp = str(inp.get("file_path") or inp.get("path") or inp.get("notebook_path") or "")
        if name == "Skill":
            sk = inp.get("skill", "?")
            self.skills[sk] += 1
            self.skill_last[sk] = max(self.skill_last.get(sk, ""), ts[:10])
        if name in ("Read", "read_file") or name.endswith("read_text_file"):
            m = re.search(r"skills/([^/]+)/SKILL\.md$", fp)
            if m:
                self.skills[m.group(1) + " (read)"] += 1
                self.skill_last[m.group(1) + " (read)"] = max(self.skill_last.get(m.group(1) + " (read)", ""), ts[:10])
            elif fp.endswith(".md"):
                where = area_of(fp, self.root)
                tag = "" if where != "outside root" else " [outside root]"
                tag = " [tmp]" if where.startswith("tmp") else tag
                self.docs_read[tilde(fp) + tag] += 1
        if name in EDIT_TOOLS and fp:
            a = area_of(fp, self.root)
            self.edits[a] += 1
            s.edits[a] += 1
            f = folder_of(fp, self.root)
            self.folders[f] += 1
            s.folders[f] += 1
        text = fp
        if name in SHELL_TOOLS:
            cmd = inp.get("command") or inp.get("cmd") or ""
            for head in shell_heads(cmd):
                self.bash[head] += 1
            text = " ".join(cmd) if isinstance(cmd, list) else str(cmd)
        for mk in self.marker_list:
            if mk in text:
                s.markers[mk] += 1
                self.markers[mk] += 1

    def error(self, name, text):
        text = text or ""
        if not ERROR_WORDS.search(text[:400]):
            return
        masked = re.sub(r"\d+", "N", re.sub(r"(?:~|/)[\w./@+<>-]+", "<path>", clip(text, 400)))
        key = re.split(r"(?<=[.!?])\s|\. Did you mean|Note:", masked)[0][:110]
        if RETRY.search(text[:400]):
            rk = (name, key[:110])
            self.retries[rk] += 1
            self.retry_examples.setdefault(rk, clip(text, 300))
        elif POLICY.search(text[:400]):
            reason = re.search(r"Reason: \[([^\]]+)\]", text)
            pkey = (name, reason.group(1) if reason else key[:90])
            self.policy[pkey] += 1
            self.policy_examples.setdefault(pkey, clip(text, 300))
        else:
            self.errors[(name, key)] += 1
            self.error_examples.setdefault((name, key), clip(text, 300))

    def correction(self, s, text, ts, agent_before, last_action):
        self.prompts += 1
        s.prompts += 1
        if is_correction(text, last_action):
            s.corrections += 1
            self.corrections.append({"host": s.host, "session": s.sid, "at": ts[:16], "said": clip(text),
                                     "agent_before": clip(agent_before, 200), "last_action": last_action})


def claude_file(path, t, s):
    agent_before, last_action = "", ""
    names = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            o = json.loads(line)
        except json.JSONDecodeError:
            continue
        ts = o.get("timestamp") or ""
        if o.get("type") not in ("user", "assistant") or not t.touch(s, ts, o.get("cwd")):
            continue
        uid = o.get("uuid")
        if uid:
            if uid in t.seen_uuids:
                continue
            t.seen_uuids.add(uid)
        m = o.get("message") or {}
        if o.get("type") == "assistant":
            for b in m.get("content") or []:
                if b.get("type") == "tool_use":
                    names[b.get("id")] = b.get("name")
                    t.tool(s, b.get("name", "?"), b.get("input"), ts)
                    last_action = f"{b.get('name')} {target_of(b.get('input'))}".strip()
                elif b.get("type") == "text":
                    agent_before = b.get("text", "")
        elif not o.get("isMeta"):
            content = m.get("content")
            if isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"):
                        c = b.get("content")
                        text = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                        t.error(names.get(b.get("tool_use_id"), "?"), text)
            if o.get("isSidechain") or "/subagents/" in str(path):
                continue
            for text in user_texts(content):
                if genuine(text):
                    t.correction(s, text, ts, agent_before, last_action)


def codex_file(path, t, s):
    agent_before, last_action = "", ""
    names = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            o = json.loads(line)
        except json.JSONDecodeError:
            continue
        if o.get("type") == "session_meta":
            s.start = s.start or area_of((o.get("payload") or {}).get("cwd", "") + "/x", t.root)
            continue
        ts = o.get("timestamp") or ""
        if o.get("type") != "response_item" or not t.touch(s, ts):
            continue
        p = o.get("payload") or {}
        kind = p.get("type")
        if kind in ("function_call", "custom_tool_call", "local_shell_call"):
            inp = p.get("arguments") or p.get("input") or p.get("action") or {}
            if isinstance(inp, str):
                try:
                    inp = json.loads(inp)
                except json.JSONDecodeError:
                    inp = {"command": inp}
            name = p.get("name", kind)
            names[p.get("call_id")] = name
            t.tool(s, name, inp, ts)
            last_action = f"{name} {target_of(inp if isinstance(inp, dict) else {})}".strip()
        elif kind in ("function_call_output", "custom_tool_call_output"):
            out = p.get("output")
            out = out if isinstance(out, str) else json.dumps(out)
            if re.search(r"(?i)exit(?:ed with)? code:?\s*[1-9]|\"exit_code\":\s*[1-9]", out or ""):
                t.error(names.get(p.get("call_id"), "?"), out)
        elif kind == "message" and p.get("role") == "assistant":
            agent_before = " ".join(b.get("text", "") for b in p.get("content") or [] if isinstance(b, dict))
        elif kind == "message" and p.get("role") == "user":
            for text in user_texts(p.get("content")):
                if genuine(text):
                    t.correction(s, text, ts, agent_before, last_action)


def codex_cwd(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            first = json.loads(f.readline())
        return (first.get("payload") or {}).get("cwd", "")
    except (OSError, json.JSONDecodeError):
        return ""


def week_of(ts):
    iso = datetime.date.fromisoformat(ts[:10]).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def history(root, days, max_corrections, also=(), since=None, markers=(), per_session=False):
    root = Path(root).resolve()
    roots = [str(root)] + [str(Path(a).expanduser().resolve()) for a in also]
    since = since or time.strftime("%Y-%m-%d", time.gmtime(time.time() - days * 86400))
    cutoff = time.mktime(time.strptime(since, "%Y-%m-%d")) - 86400
    t = Tally(root, since, list(markers))
    base = home() / ".claude/projects"
    encs = [encode(r) for r in roots]
    dirs = [d for d in sorted(base.iterdir()) if any(d.name == e or d.name.startswith(e + "-") for e in encs)] if base.is_dir() else []
    for d in dirs:
        for f in sorted(d.glob("*.jsonl")):
            if f.stat().st_mtime < cutoff:
                continue
            s = t.sessions.setdefault(("claude", f.stem), Session("claude", f.stem, f))
            claude_file(f, t, s)
        for f in sorted(d.glob("*/subagents/*.jsonl")):
            if f.stat().st_mtime < cutoff:
                continue
            parent = f.parent.parent.name
            s = t.sessions.setdefault(("claude", parent), Session("claude", parent, f))
            before = s.lines
            claude_file(f, t, s)
            if s.lines > before:
                s.subagents += 1
    cbase = home() / ".codex/sessions"
    if cbase.is_dir():
        for f in sorted(cbase.rglob("*.jsonl")):
            if f.stat().st_mtime >= cutoff and codex_cwd(f).startswith(tuple(roots)):
                s = t.sessions.setdefault(("codex", f.stem), Session("codex", f.stem, f))
                codex_file(f, t, s)
    active = [s for s in t.sessions.values() if s.first]
    per_dir = collections.Counter()
    for s in active:
        per_dir[tilde(Path(s.path).parent if "/subagents/" not in str(s.path) else Path(s.path).parents[2])] += 1
    seen_text, corrections = set(), []
    for c in sorted(t.corrections, key=lambda c: c["at"], reverse=True):
        k = re.sub(r"\W+", " ", c["said"].lower())[:160]
        if k not in seen_text:
            seen_text.add(k)
            corrections.append(c)
    others = []
    if (home() / ".t3").exists() and t.mcp.get("t3-code"):
        others.append("T3 Code works here (its children's transcripts are in ~/.t3 and were not read)")
    out = {
        "root": str(root),
        "since": since,
        "transcript_dirs": dict(per_dir.most_common()),
        "sessions": dict(collections.Counter(s.host for s in active)),
        "other_hosts": others,
        "sessions_by_week": dict(sorted(collections.Counter(week_of(s.first) for s in active).items())),
        "sessions_by_start": dict(collections.Counter(s.start or "?" for s in active).most_common()),
        "sessions_with_subagents": sum(1 for s in active if s.subagents),
        "user_prompts": t.prompts,
        "corrections_total": len(corrections),
        "corrections_truncated": len(corrections) > max_corrections,
        "corrections": corrections[:max_corrections],
        "edits_by_area": dict(t.edits.most_common()),
        "edits_by_folder": dict(t.folders.most_common(40)),
        "markers_total": {mk: {"calls": t.markers[mk], "sessions": sum(1 for s in active if s.markers.get(mk))} for mk in markers},
        "tool_errors": [{"tool": n, "count": c, "example": t.error_examples[(n, k)]}
                        for i, ((n, k), c) in enumerate(t.errors.most_common()) if i < 25 or (c >= 3 and i < 80)],
        "policy_blocks": [{"tool": n, "reason": r, "count": c, "example": t.policy_examples[(n, r)]} for (n, r), c in t.policy.most_common(25)],
        "classifier_retries": [{"tool": n, "count": c, "example": t.retry_examples[(n, k)]} for (n, k), c in t.retries.most_common(15)],
        "tool_use": dict(t.tools.most_common(40)),
        "mcp_servers_used": dict(t.mcp.most_common()),
        "skills_used": {k: {"count": v, "last_used": t.skill_last.get(k), "installed": installed_skill(k.replace(" (read)", ""), root)}
                        for k, v in t.skills.most_common()},
        "bash_heads": dict(t.bash.most_common(30)),
        "docs_read": dict(t.docs_read.most_common(30)),
    }
    if per_session:
        out["per_session"] = [{"host": s.host, "session": s.sid, "first": s.first[:16], "last": s.last[:16], "start": s.start,
                               "prompts": s.prompts, "corrections": s.corrections, "subagents": s.subagents,
                               "edits": dict(s.edits), "folders": dict(s.folders), "markers": dict(s.markers)}
                              for s in sorted(active, key=lambda s: s.first)]
    return out


def take_snapshot(data, folder):
    root = Path(data["root"])
    for e in data["rule_files"]:
        dest = folder / e["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(read(root / e["path"]), encoding="utf-8")


def compare_snapshot(data, folder):
    root = Path(data["root"])
    out = {}
    for e in data["rule_files"]:
        old = folder / e["path"]
        if not old.exists():
            out[e["path"]] = "new since the snapshot"
            continue
        diff = list(difflib.unified_diff(read(old).splitlines(), read(root / e["path"]).splitlines(), lineterm="", n=0))
        added = sum(1 for d in diff if d.startswith("+") and not d.startswith("+++"))
        removed = sum(1 for d in diff if d.startswith("-") and not d.startswith("---"))
        if added or removed:
            heads = sorted({d[1:].strip() for d in diff if d[:1] in "+-" and d[1:].lstrip().startswith("#")})
            out[e["path"]] = {"added": added, "removed": removed, "headings_touched": heads[:20]}
    for old in folder.rglob("*.md"):
        rel = str(old.relative_to(folder))
        if rel not in {e["path"] for e in data["rule_files"]}:
            out[rel] = "removed since the snapshot"
    return out


def summary(data):
    lines = []
    def top(name, d, n=15):
        if not d:
            return
        lines.append(f"{name}:")
        items = d.items() if isinstance(d, dict) else enumerate(d)
        for k, v in list(items)[:n]:
            lines.append(f"  {k}: {v}" if not isinstance(v, dict) else f"  {k}: " + ", ".join(f"{a}={b}" for a, b in v.items()))
    if "load_chains" in data:
        lines.append(f"root {data['root']}  profile {data.get('profile')}")
        for e in data["rule_files"]:
            lines.append(f"  rule {e['path']}  {e['lines']} lines" + (f" -> {e['symlink_to']}" if e.get("symlink_to") else ""))
        for c in data["load_chains"]:
            lines.append(f"  start {c['start']}: claude {c['claude']['project_lines']} project lines + {c['claude']['memory_lines']} memory, codex files {len(c['codex']['files'])}")
        for r in data.get("readmes", []):
            lines.append(f"  readme {r['path']}: {r['lines']} lines, last commit {r.get('last_commit')}, {r.get('commits_since_in_repo')} build or script commits since, shares lines with {r.get('shared_with_rules')}")
            for kind, gone in (r.get("unmentioned") or {}).items():
                lines.append(f"    never mentions these {kind}: {', '.join(gone[:20])}")
        if "changed_since_snapshot" in data:
            lines.append(f"changed since snapshot: {json.dumps(data['changed_since_snapshot'])[:600]}")
        lines.append(f"memory index: {data.get('memory_index')}")
        lines.append(f"duplicate lines: {len(data['duplicate_lines'])}")
        lines.append(f"project skills: " + ", ".join(f"{s['name']}({s['lines']})" for s in data["project_skills"]))
        lines.append(f"mcp: {data['mcp_servers']}")
        lines.append("findings:")
        for f in data["findings"]:
            lines.append(f"  [{f['kind']}] {f['where']}: {f['detail'] if isinstance(f['detail'], str) else json.dumps(f['detail'])[:200]}")
    else:
        for k in ("root", "since", "sessions", "other_hosts", "sessions_with_subagents", "user_prompts", "corrections_total", "corrections_truncated"):
            lines.append(f"{k}: {data.get(k)}")
        for k in ("sessions_by_week", "sessions_by_start", "transcript_dirs", "edits_by_area", "edits_by_folder", "markers_total",
                  "mcp_servers_used", "skills_used", "bash_heads", "docs_read", "tool_use"):
            top(k, data.get(k))
        lines.append("tool_errors (count 3 or more):")
        for e in data["tool_errors"]:
            if e["count"] >= 3:
                lines.append(f"  {e['count']} {e['tool']}: {e['example'][:150]}")
        lines.append("policy_blocks:")
        for e in data["policy_blocks"][:10]:
            lines.append(f"  {e['count']} {e['tool']}: {e['reason'][:120]}")
        lines.append("classifier_retries:")
        for e in data.get("classifier_retries", [])[:8]:
            lines.append(f"  {e['count']} {e['tool']}: {e['example'][:150]}")
        lines.append("corrections (newest first):")
        for c in data["corrections"][:25]:
            lines.append(f"  {c['at']} {c['session'][:8]} [{c['last_action'][:60]}] {c['said'][:160]}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inventory")
    a.add_argument("root")
    h = sub.add_parser("history")
    h.add_argument("root")
    h.add_argument("--days", type=int, default=30)
    h.add_argument("--since", help="YYYY-MM-DD; overrides --days")
    h.add_argument("--max-corrections", type=int, default=150)
    h.add_argument("--also", action="append", default=[], help="an earlier folder name of the same project; repeatable")
    h.add_argument("--marker", action="append", default=[], help="text to count per session in commands and edited paths; repeatable")
    h.add_argument("--per-session", action="store_true", help="add one row per session")
    a.add_argument("--snapshot", help="copy every rule file into this folder, so a later pass can --compare")
    a.add_argument("--compare", help="a folder an earlier --snapshot wrote; reports lines added and removed per rule file")
    for p in (a, h):
        p.add_argument("--out", help="write the JSON here instead of stdout")
        p.add_argument("--summary", action="store_true", help="print a short text digest instead of JSON (with --out, both)")
    args = ap.parse_args(argv)
    if not Path(args.root).is_dir():
        ap.error(f"not a folder: {args.root}")
    if args.cmd == "inventory":
        data = inventory(args.root)
        if args.compare:
            data["changed_since_snapshot"] = compare_snapshot(data, Path(args.compare))
        if args.snapshot:
            take_snapshot(data, Path(args.snapshot))
    else:
        data = history(args.root, args.days, args.max_corrections, args.also, args.since, args.marker, args.per_session)
    text = json.dumps(data, indent=1, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    if args.summary:
        print(summary(data))
    elif not args.out:
        print(text)


if __name__ == "__main__":
    sys.exit(main())
